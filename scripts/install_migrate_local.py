"""Back up, install, verify and migrate a local QualityVision checkout."""
import argparse
from contextlib import closing
import os
from itertools import zip_longest
from pathlib import Path
import platform
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import venv
from zipfile import ZipFile

from scripts.backup_local import DATABASE, ROOT, archive_name, create_backup, verify_database


def run(*args, cwd=ROOT, env=None):
    subprocess.run(args, cwd=cwd, env=env, check=True)


def require_stopped():
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", 8000)) == 0:
            raise SystemExit("Stop the local backend on port 8000 before migrating.")


def snapshot(database, destination):
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(destination)) as target:
            source.backup(target)


def compare_original_rows(before, after):
    """Allow new rows and the intentional backfill of missing batch product IDs."""
    with closing(sqlite3.connect(before)) as original, closing(sqlite3.connect(after)) as migrated:
        original.row_factory = sqlite3.Row
        migrated.row_factory = sqlite3.Row
        tables = (
            "suppliers", "products", "model_profiles", "batches", "inspections", "delivery_events",
            "inspection_sessions", "inspection_session_items", "training_jobs", "general_sessions",
            "general_frames", "general_observations", "batch_policies", "batch_unit_evidence",
            "nonconformance_reports",
        )
        for table in tables:
            columns = [field[1] for field in original.execute(f"PRAGMA table_info({table})")]
            if not columns:
                continue
            # Column names come from SQLite metadata and are quoted as identifiers.
            selection = ", ".join('"' + column.replace('"', '""') + '"' for column in columns)
            query = f"SELECT {selection} FROM {table}"
            new_rows = {row["id"]: row for row in migrated.execute(query)}
            for row in original.execute(query):
                current = new_rows.get(row["id"])
                if current is None:
                    raise ValueError(f"Migration lost an existing {table} record")
                for column in columns:
                    if table == "batches" and column == "product_id" and row[column] is None:
                        continue
                    if row[column] != current[column]:
                        raise ValueError(f"Migration changed existing {table}.{column}")


def verify_models(app, scratch):
    from PIL import Image

    from backend.model_registry import BUILTINS, calibration_values, model_paths
    from backend.models import ModelProfile, Product

    with app.app_context():
        model_root = Path(app.config["MODEL_FOLDER"])
        image_path = scratch / "model-smoke.png"
        Image.new("RGB", (224, 224), (80, 120, 170)).save(image_path)
        for sku, name, category in BUILTINS:
            folder = model_root if category == "bottle" else model_root / category
            canonical = (folder / f"patchcore_{category}_v1.pt", folder / "threshold.json")
            profiles = ModelProfile.query.join(Product).filter(Product.sku == sku).all()
            candidates = {
                ((ROOT / profile.checkpoint_path).resolve(), (ROOT / profile.calibration_path).resolve()): profile
                for profile in profiles if profile.status == "Ready"
            }
            version = f"patchcore-{category}-v1"
            matching = next((profile for profile in profiles if profile.model_version == version), None)
            if matching is not None:
                paths = ((ROOT / matching.checkpoint_path).resolve(), (ROOT / matching.calibration_path).resolve())
                candidates.setdefault(paths, matching)
            if canonical not in candidates and (any(path.is_file() for path in canonical) or not candidates):
                candidates[canonical] = ModelProfile(
                    checkpoint_path=str(canonical[0]), calibration_path=str(canonical[1]), model_version=version,
                )
            for (checkpoint, calibration), profile in candidates.items():
                if not checkpoint.is_file() and not calibration.is_file():
                    print(f"SKIP {name} ({profile.model_version}): local checkpoint and calibration are absent")
                    continue
                from backend.ai.inspection import InspectionEngine

                paths = model_paths(profile)
                calibration_values(profile)
                engine = InspectionEngine(
                    model_path=paths[0], calibration_path=paths[1], heatmap_dir=scratch / "model-heatmaps",
                )
                result = engine.inspect(image_path)
                with Image.open(result["heatmap_image"]) as heatmap:
                    heatmap.verify()
                print(f"PASS {name} ({result['model_version']}): checkpoint load, CPU inference and PNG heatmap")
                del engine


def verify_and_migrate(archive, apply):
    from backend.app import create_app
    from backend.extensions import db

    with tempfile.TemporaryDirectory(prefix="qualityvision-migration-") as directory:
        scratch = Path(directory)
        before = scratch / "original.db"
        rehearsal = scratch / "rehearsal.db"
        if archive:
            with ZipFile(archive) as source, before.open("xb") as destination:
                with source.open(DATABASE) as original:
                    shutil.copyfileobj(original, destination)
            shutil.copy2(before, rehearsal)
        elif not apply and (ROOT / DATABASE).exists():
            snapshot(ROOT / DATABASE, before)
            shutil.copy2(before, rehearsal)
        app = create_app({
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{rehearsal}",
            "UPLOAD_FOLDER": scratch / "uploads",
            "HEATMAP_FOLDER": scratch / "heatmaps",
            "REFERENCE_FOLDER": scratch / "references",
        })
        verify_database(rehearsal)
        if before.exists():
            compare_original_rows(before, rehearsal)
        health = app.test_client().get("/api/health", headers={"Origin": "http://127.0.0.1:5173"})
        if health.status_code != 200 or health.json["database"] != "connected":
            raise RuntimeError("Local API health check failed")
        if health.headers.get("Access-Control-Allow-Origin") != "http://127.0.0.1:5173":
            raise RuntimeError("The frontend origin is not allowed by the backend")
        verify_models(app, scratch)
        with app.app_context():
            db.engine.dispose()
        print("PASS SQLite rehearsal, original records, foreign keys and API health")
        if apply:
            require_stopped()
            live_file = ROOT / DATABASE
            if before.exists():
                verify_database(live_file)
                with closing(sqlite3.connect(before)) as saved, closing(
                    sqlite3.connect(live_file.as_uri() + "?mode=ro", uri=True)
                ) as live_before:
                    if any(left != right for left, right in zip_longest(saved.iterdump(), live_before.iterdump())):
                        raise RuntimeError("The database changed after backup. Stop other writers and rerun.")
            elif live_file.exists():
                raise RuntimeError("A database appeared during installation. Rerun to back it up first.")
            live = create_app()
            with live.app_context():
                db.engine.dispose()
            verify_database(live_file)
            if before.exists():
                compare_original_rows(before, live_file)
            print("PASS local database migration")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true",
                        help="Use this Python environment to check a copy without installing or migrating live data")
    parser.add_argument("--backup-dir", type=Path, default=Path.home() / "QualityVision_Backups")
    args = parser.parse_args()
    os.chdir(ROOT)
    env = {**os.environ, "HF_HUB_OFFLINE": "1", "VITE_API_BASE_URL": "http://127.0.0.1:8000"}
    os.environ["HF_HUB_OFFLINE"] = "1"
    if args.verify_only:
        verify_and_migrate(None, False)
        return
    if sys.version_info[:2] != (3, 12) or platform.system() != "Darwin" or platform.machine() != "arm64":
        raise SystemExit("Run installation with native Apple Silicon Python 3.12 on your Mac.")
    if int(platform.mac_ver()[0].split(".")[0]) < 15:
        raise SystemExit("The pinned Apple Silicon OpenCV wheel requires macOS 15 or newer.")
    for command in ("git", "node", "bun"):
        if not shutil.which(command):
            raise SystemExit(f"Install {command} before running this script.")
    state = subprocess.check_output(("git", "status", "--porcelain", "--untracked-files=no"), text=True)
    if state:
        raise SystemExit("Commit or separately preserve tracked changes first. Untracked work is left in place.")
    require_stopped()
    os.umask(0o077)
    archive = None
    if (ROOT / DATABASE).exists():
        archive = create_backup(ROOT, args.backup_dir.resolve() / archive_name())
        print(f"Verified backup: {archive}", flush=True)
    else:
        print("No existing SQLite database. The script will initialize a new one.", flush=True)
    env_path = ROOT / ".venv-qualityvision-v2"
    if not (env_path / "bin/python").is_file():
        venv.create(env_path, with_pip=True)
    python = str(env_path / "bin/python")
    run(python, "-m", "pip", "install", "-r", "backend/requirements-ai-lock.txt", "-r", "backend/requirements-web.txt")
    run(python, "-m", "pip", "check")
    run(python, "-m", "pytest", "-q", "-rs", "backend/tests", env=env)
    run("bun", "install", "--frozen-lockfile", cwd=ROOT / "frontend")
    run("bun", "run", "test", cwd=ROOT / "frontend")
    run("bun", "run", "build", cwd=ROOT / "frontend", env=env)
    run(python, "-c", "import sys; from scripts.install_migrate_local import verify_and_migrate; "
        "verify_and_migrate(sys.argv[1] or None, True)", str(archive or ""), env=env)


if __name__ == "__main__":
    main()
