#!/bin/zsh
# Build "Template Library.app" into the folder given as $1.
set -e
HERE="${0:A:h}"
OUT="${1:?usage: build.sh <output folder>}"
APP="$OUT/Template Library.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
TMP="$(mktemp -d)"
for arch in arm64 x86_64; do
  swiftc -O -parse-as-library -swift-version 5 -target $arch-apple-macos14.0 \
    -o "$TMP/$arch" "$HERE/TemplateLibrary.swift"
done
lipo -create "$TMP/arm64" "$TMP/x86_64" -output "$APP/Contents/MacOS/Template Library"
rm -rf "$TMP"
cp "$HERE/Info.plist" "$APP/Contents/Info.plist"
[[ -f "$HERE/AppIcon.icns" ]] && cp "$HERE/AppIcon.icns" "$APP/Contents/Resources/"
codesign --force --sign - "$APP"
echo "built $APP"
