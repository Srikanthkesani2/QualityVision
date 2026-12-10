from pathlib import Path
import sqlite3, tempfile, zipfile, datetime
ROOT=Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    out=Path.home()/"QualityVision_Backups"
    out.mkdir(exist_ok=True)
    target=out/("local_"+datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")+".zip")
    with tempfile.TemporaryDirectory() as d:
        db=Path(d)/"qualityvision.db"
        with sqlite3.connect(f"file:{ROOT / 'instance/qualityvision.db'}?mode=ro",uri=True) as src, sqlite3.connect(db) as dst:
            src.backup(dst)
            assert dst.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        with zipfile.ZipFile(target,"x",zipfile.ZIP_DEFLATED) as z:
            z.write(db,"instance/qualityvision.db")
            for folder in ["storage/uploads","storage/heatmaps","artifacts/models","artifacts/evaluation"]:
                for p in (ROOT/folder).rglob("*"):
                    if p.is_file() and not p.is_symlink(): z.write(p,p.relative_to(ROOT))
        with zipfile.ZipFile(target) as z: assert z.testzip() is None
    print(target)
