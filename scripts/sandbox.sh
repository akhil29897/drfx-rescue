#!/bin/zsh
# Try the installer without touching Resolve: a RAM disk stands in for
# Resolve's Templates folder, and the app from the disk image installs into it.
#
#   scripts/sandbox.sh "<path to .dmg>" [size in GB, default 4]
#   scripts/sandbox.sh --close
#
# The RAM disk uses memory, not drive space, and is gone when ejected.
set -e
SB="/Volumes/Resolve Sandbox"
if [[ "$1" == "--close" ]]; then
  pkill -f "Template Library.app/Contents/MacOS" 2>/dev/null || true
  [[ -d "$SB" ]] && diskutil eject "$SB" >/dev/null && echo "Sandbox ejected."
  for v in /Volumes/*/Library/packs.json(N); do hdiutil detach -quiet "${v:h:h}" && echo "Detached ${v:h:h}"; done
  exit 0
fi
DMG="${1:?usage: sandbox.sh <dmg> [GB] | --close}"
GB="${2:-4}"
[[ -d "$SB" ]] || {
  DEV=$(hdiutil attach -nomount ram://$(( GB * 2097152 )) | awk '{print $1}')
  diskutil erasevolume APFS "Resolve Sandbox" "$DEV" >/dev/null
}
mkdir -p "$SB/Fusion/Templates" "$SB/Fonts"
VOL=$(hdiutil attach "$DMG" | awk -F'\t' '/\/Volumes\//{print $NF}' | tail -1)
open -n -a "$VOL/Template Library.app" \
  --env "TL_TARGET=$SB/Fusion/Templates" --env "TL_FONTS_TARGET=$SB/Fonts" --env "TL_IGNORE_RESOLVE=1"
open "$SB/Fusion/Templates"
echo "Sandbox ready: the app installs into $SB/Fusion/Templates. Close with: sandbox.sh --close"
