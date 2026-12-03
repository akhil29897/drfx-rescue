#!/bin/zsh
# Step 7: build the installer disk image from an archive.
#
#   scripts/build_dmg.sh "<archive>" groups/motionvfx.json ["<Volume Name>"] [--keep-staging]
#
# Makes "<archive>/<Volume Name>.dmg" holding Template Library.app, grouped and
# original packs, fonts and the checker. Mounts it read-only to verify every pack,
# then removes the staging folder (unless --keep-staging).
set -e
HERE="${0:A:h}"
ARCHIVE="${1:A}"
GROUPS="${2:A}"
[[ -d "$ARCHIVE/01 Originals" && -f "$GROUPS" ]] || { echo "usage: build_dmg.sh <archive> <groups.json> [volume name] [--keep-staging]"; exit 1; }
VENDOR=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1])).get("vendor","Template"))' "$GROUPS")
NAME="${3:-$VENDOR Library}"
[[ "$NAME" == --* ]] && NAME="$VENDOR Library"
KEEP=0; [[ " $* " == *" --keep-staging "* ]] && KEEP=1
STAGE="$ARCHIVE/build/$NAME"
DMG="$ARCHIVE/$NAME.dmg"

orig_kb=$(du -sk "$ARCHIVE/01 Originals/Resolve drfx" | awk '{print $1}')
free_kb=$(df -k "$ARCHIVE" | tail -1 | awk '{print $4}')
need_kb=$(( orig_kb * 4 ))   # grouped packs (~1.5x) + disk image (~2.5x), originals are clones
if (( free_kb < need_kb )); then
  echo "Need about $(( need_kb / 1048576 )) GB free, have $(( free_kb / 1048576 )) GB. Free space first."; exit 1
fi

rm -rf "$STAGE"; mkdir -p "$STAGE/Library"
python3 -I "$HERE/regroup.py" "$ARCHIVE" --groups "$GROUPS" --out "$STAGE/Library/Grouped packs" | tail -1
python3 -I "$HERE/make_library.py" "$ARCHIVE" "$STAGE" --groups "$GROUPS"
zsh "$HERE/../app/build.sh" "$STAGE"
ln -sfn /Applications "$STAGE/Applications"

rm -f "$DMG"
hdiutil create -quiet -volname "$NAME" -srcfolder "$STAGE" -fs APFS -format ULFO "$DMG"

MNT=$(mktemp -d)
hdiutil attach -quiet -readonly -nobrowse -mountpoint "$MNT" "$DMG"
bad=0
for d in "Grouped packs" "Original packs"; do
  for f in "$STAGE/Library/$d"/*.drfx; do
    cmp -s "$f" "$MNT/Library/$d/${f:t}" || { echo "MISMATCH: $d/${f:t}"; bad=1; }
  done
done
hdiutil detach -quiet "$MNT"
(( bad )) && { echo "Disk image check failed; staging kept at $STAGE"; exit 1; }
echo "Verified every pack inside the disk image."
(( KEEP )) || rm -rf "$ARCHIVE/build"
echo "Built $DMG ($(du -h "$DMG" | cut -f1))"
