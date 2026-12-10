"""Create, validate or restore a QualityVision archive while Flask is stopped."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import sqlite3
import stat
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DATABASE = "instance/qualityvision.db"
MANAGED = ("storage/uploads", "storage/heatmaps", "artifacts/models", "artifacts/evaluation", "data/reference")
MANIFEST = "manifest.json"
MAX_BYTES = 16 * 1024**3
MAX_FILES = 50_000


def verify_database(database):
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity check failed")
        if connection.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("SQLite foreign key check failed")
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"batches", "suppliers", "inspections"} <= tables:
            raise ValueError("Database does not contain the QualityVision schema")


def checksum(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def create_backup(root, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    sources = {}
    for managed in MANAGED:
        for path in (root / managed).rglob("*"):
            if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root.resolve()):
                sources[path.relative_to(root).as_posix()] = path
    with tempfile.TemporaryDirectory(dir=destination.parent) as directory:
        temp = Path(directory)
        database = temp / "snapshot.db"
        with closing(sqlite3.connect((root / DATABASE).resolve().as_uri() + "?mode=ro", uri=True)) as source:
            with closing(sqlite3.connect(database)) as snapshot:
                source.backup(snapshot)
        verify_database(database)
        sources[DATABASE] = database
        archive = temp / "backup.zip"
        with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as output:
            manifest = {}
            for name, path in sorted(sources.items()):
                output.write(path, name)
                manifest[name] = {"size": path.stat().st_size, "sha256": checksum(path)}
            output.writestr(MANIFEST, json.dumps({"version": 1, "files": manifest}))
        extract_verified(archive, temp / "verification")
        # Link publishes a complete file without replacing an existing archive.
        destination.hardlink_to(archive)
    return destination


def allowed_name(name):
    path = PurePosixPath(name)
    return (
        name == path.as_posix()
        and not path.is_absolute()
        and ".." not in path.parts
        and "\\" not in name
        and ":" not in name
        and (name == DATABASE or any(name.startswith(prefix + "/") for prefix in MANAGED))
    )


def extract_verified(archive, staging):
    with zipfile.ZipFile(archive) as source:
        infos = source.infolist()
        names = {info.filename for info in infos}
        if len(infos) > MAX_FILES or len(names) != len(infos) or sum(info.file_size for info in infos) > MAX_BYTES:
            raise ValueError("Archive contains duplicate entries or exceeds backup limits")
        if MANIFEST not in names or DATABASE not in names or source.getinfo(MANIFEST).file_size > 16 * 1024**2:
            raise ValueError("Archive manifest or database is missing or invalid")
        manifest = json.loads(source.read(MANIFEST))
        if manifest.get("version") != 1 or set(manifest.get("files", {})) != names - {MANIFEST}:
            raise ValueError("Archive manifest does not match its entries")
        for info in infos:
            if info.filename == MANIFEST:
                continue
            kind = stat.S_IFMT(info.external_attr >> 16)
            if not allowed_name(info.filename) or kind not in (0, stat.S_IFREG) or info.is_dir():
                raise ValueError(f"Unsafe archive entry {info.filename!r}")
            expected = manifest["files"][info.filename]
            if expected["size"] != info.file_size:
                raise ValueError(f"Size mismatch for {info.filename}")
            destination = staging / info.filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            with source.open(info) as reader, destination.open("xb") as writer:
                shutil.copyfileobj(reader, writer)
            if checksum(destination) != expected["sha256"]:
                raise ValueError(f"Checksum mismatch for {info.filename}")
    verify_database(staging / DATABASE)


def archive_name():
    return datetime.now(timezone.utc).strftime("qualityvision-%Y%m%dT%H%M%S%fZ.zip")


def restore_backup(root, archive, backup_dir, *, confirmed=False):
    if not confirmed:
        raise ValueError("Explicit confirmation is required to restore live data")
    pre_restore = backup_dir / archive_name()
    with tempfile.TemporaryDirectory(prefix=".qv-restore-", dir=root) as staging:
        stage = Path(staging)
        incoming = stage / "incoming"
        extract_verified(archive, incoming)
        for name in (*MANAGED, DATABASE, DATABASE + "-wal", DATABASE + "-shm", DATABASE + "-journal"):
            target = root / name
            if target.resolve() != root.resolve() / name:
                raise ValueError(f"Restore target contains a symlink: {name}")
        create_backup(root, pre_restore)
        moved = []
        installed = []
        try:
            for name in (*MANAGED, DATABASE, DATABASE + "-wal", DATABASE + "-shm", DATABASE + "-journal"):
                target = root / name
                saved = stage / "previous" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    saved.parent.mkdir(parents=True, exist_ok=True)
                    target.rename(saved)
                    moved.append((saved, target))
                replacement = incoming / name
                if replacement.exists():
                    replacement.rename(target)
                    installed.append(target)
            verify_database(root / DATABASE)
        except BaseException:
            for target in reversed(installed):
                if target.is_dir():
                    shutil.rmtree(target)
                else:
                    target.unlink()
            for saved, target in reversed(moved):
                saved.rename(target)
            raise
    return pre_restore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path.home() / "QualityVision_Backups")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("create")
    validate = commands.add_parser("validate")
    validate.add_argument("archive", type=Path)
    restore = commands.add_parser("restore")
    restore.add_argument("archive", type=Path)
    restore.add_argument("--confirm-restore", action="store_true")
    args = parser.parse_args()
    if args.command == "validate":
        with tempfile.TemporaryDirectory() as temp:
            extract_verified(args.archive, Path(temp))
        print("Archive checksums, paths and SQLite integrity verified.")
    elif args.command == "restore":
        print("Pre-restore backup:", restore_backup(ROOT, args.archive, args.directory, confirmed=args.confirm_restore))
    else:
        print(create_backup(ROOT, args.directory / archive_name()))


if __name__ == "__main__":
    main()
