#!/bin/zsh
# Steps 1 to 4 plus a Resolve baseline, in one go:
#
#   scripts/rescue.sh "<archive folder>" [--vendor MotionVFX] [archive.py options...]
#
# Back up and unpack the packs, write one spec per template, keep the fonts,
# build the searchable index, then record what the running Resolve provides.
# Nothing installed is changed.
set -e
HERE="${0:A:h}"
OUT="${1:?usage: rescue.sh <archive folder> [archive.py options]}"; shift
python3 -I "$HERE/archive.py" --out "$OUT" "$@"
python3 -I "$HERE/extract.py" "${OUT:A}"
python3 -I "$HERE/fonts.py" "${OUT:A}"
python3 -I "$HERE/build_index.py" "${OUT:A}"
mkdir -p "${OUT:A}/05 Checks/baselines"
python3 "$HERE/check_resolve.py" --archive "${OUT:A}" --baseline || true
for f in "$HOME/Library/Application Support/Template Library/baselines/"*.json(N); do cp -n "$f" "${OUT:A}/05 Checks/baselines/" || true; done
echo
echo "Done. Open ${OUT:A}/index.html to browse every template."
