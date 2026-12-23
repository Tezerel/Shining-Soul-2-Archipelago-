"""Builds the installable world: dist/shining_soul_2_ap.apworld

    python tools/build_apworld.py
"""
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "shining_soul_2_ap"
SOURCE = ROOT / NAME / NAME
OUT = ROOT / "dist" / f"{NAME}.apworld"
VERSION = "0.1.10"
GAME = "Shining Soul 2"


def build() -> None:
    files = {}
    for path in sorted(SOURCE.rglob("*")):
        rel = path.relative_to(SOURCE).as_posix()
        if path.is_file() and "__pycache__" not in rel and path.suffix in (".py", ".md"):
            files[rel] = path.read_text(encoding="utf-8")      # also turns CRLF into LF
    files["LICENSE"] = (ROOT / "LICENSE").read_text(encoding="utf-8")
    for rel, text in files.items():
        if rel.endswith(".py"):
            compile(text, rel, "exec")
    manifest = {"game": GAME, "world_version": VERSION, "minimum_ap_version": "0.6.1", "version": 7, "compatible_version": 7}
    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{NAME}/archipelago.json", json.dumps(manifest, indent=2))
        for rel, text in files.items():
            z.writestr(f"{NAME}/{rel}", text)
    print(f"{OUT} ({OUT.stat().st_size // 1024} KB, {len(files)} files)")


if __name__ == "__main__":
    build()
