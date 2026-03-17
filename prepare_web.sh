#!/usr/bin/env bash
# Copies only the images that are actually linked in parts.json
# into web/public/images/ so the Next.js build can serve them.
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
DEST="$SCRIPT_DIR/web/public/images"

mkdir -p "$DEST"

python3 - << 'PYEOF'
import json, shutil, os
from pathlib import Path

base = Path(os.environ.get("SCRIPT_DIR", "."))
parts_file = base / "data" / "parts.json"
src_root = base
dest = base / "web" / "public" / "images"
dest.mkdir(parents=True, exist_ok=True)

with open(parts_file) as f:
    parts = json.load(f)

linked = {p["image_path"] for p in parts if p.get("image_path")}
print(f"Linked images: {len(linked)}")

copied = skipped = 0
for rel_path in linked:
    src = src_root / rel_path
    fname = Path(rel_path).name
    dst = dest / fname
    if src.exists():
        if not dst.exists():
            shutil.copy2(src, dst)
            copied += 1
        else:
            skipped += 1
    else:
        print(f"  MISSING: {src}")

print(f"Copied {copied} images, {skipped} already existed.")
print(f"Destination: {dest}")
PYEOF
