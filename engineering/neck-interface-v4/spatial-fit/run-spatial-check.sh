#!/usr/bin/env bash
# Usage: ./run-spatial-check.sh V2_NECK.scad V3_TORSO.scad V4_HEAD.scad V4_ASSEMBLY.FCStd OUTPUT_DIR
set -euo pipefail
if [ "$#" -ne 5 ]; then echo "usage: $0 V2_NECK.scad V3_TORSO.scad V4_HEAD.scad V4_ASSEMBLY.FCStd OUTPUT_DIR" >&2; exit 2; fi
here="$(cd "$(dirname "$0")" && pwd)"
oldneck="$(realpath "$1")"; torso="$(realpath "$2")"; head="$(realpath "$3")"; assembly="$(realpath "$4")"
out="$(realpath -m "$5")"; mkdir -p "$out"
work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT
cp "$here"/{export_v4_parts.py,check_v4_assembly.py,verify_base.py} "$work/"
export XDG_CACHE_HOME="$work/cache"
for b in jetson pi; do
 for part in skin base rail tray ducts pack pack_tray pcb cooler io cable auxiliary panels; do
  (openscad -D 'view="assembled"' -D "part=\"$part\"" -D "board=\"$b\"" -o "$work/${b}_${part}.stl" "$torso" >"$work/openscad-${b}_${part}.log" 2>&1)&
  if [ "$(jobs -pr | wc -l)" -ge 5 ]; then wait -n; fi
 done
 wait
done
for part in pitch roll head camera; do
 src="$oldneck"; if [ "$part" = head ]; then src="$head"; fi
 openscad -D 'view="assembled"' -D "part=\"$part\"" -D 'v2_offset=true' -o "$work/old_$part.stl" "$src" >"$work/openscad-neck-$part.log" 2>&1
done
export PYTHONPATH="${FREECAD_PYTHONPATH:-/usr/lib/freecad-python3/lib}${PYTHONPATH:+:$PYTHONPATH}"
"${FREECAD_PYTHON:-/usr/bin/python3}" "$work/export_v4_parts.py" "$assembly"
"${FREECAD_PYTHON:-/usr/bin/python3}" "$work/verify_base.py" "$assembly" >"$out/base-check.log"
blender -t 3 -b -noaudio --python-exit-code 1 -P "$work/check_v4_assembly.py" >"$out/v4-check.log" 2>&1
cp "$work"/{board_aabb.csv,v4-neck-moving-collision.csv,v4-static-assembly-collision.csv} "$out/"
for f in "$oldneck" "$torso" "$head" "$assembly"; do
 printf '%s  %s\n' "$(sha256sum "$f" | cut -d' ' -f1)" "$(basename "$f")"
done >"$out/input-sha256.txt"
