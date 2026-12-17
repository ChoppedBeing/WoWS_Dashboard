"""frontend/dist/assets から、index.html が参照していない古いビルド成果物を消す。

パッチZipを上書き解凍していくと、ハッシュ付きファイル名の旧アセットが
蓄積して配布物に混入するため、ビルド前にここで掃除する。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "frontend" / "dist"
ASSETS = DIST / "assets"
INDEX = DIST / "index.html"


def main() -> int:
    if not INDEX.is_file() or not ASSETS.is_dir():
        print("[prune] frontend/dist not found; skipping")
        return 0
    html = INDEX.read_text(encoding="utf-8", errors="replace")
    referenced = set(re.findall(r"assets/([A-Za-z0-9._-]+)", html))
    removed = 0
    for path in ASSETS.iterdir():
        if path.is_file() and path.name not in referenced:
            path.unlink()
            removed += 1
    print(f"[prune] removed {removed} stale frontend asset(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
