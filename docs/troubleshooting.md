# Troubleshooting

## A template shows red or blank after a Resolve update

1. Open Template Library > Library > Check Resolve (Resolve must be open with
   Preferences > System > General > External scripting using set to Local).
2. If it lists a missing node type, it also lists the templates that use it.
   Open the template's spec (`03 Template Specs/.../<name>.json`) and search
   `nodes` for that type to see which node and inputs are involved.
3. Open the `.setting` file in a text editor or paste it into a Fusion page
   (select all, copy, paste into the Nodes panel) to look at it directly.
4. Common causes:
   - A Resolve FX was renamed or removed. Replace the node in Fusion with the
     nearest match and save your own copy of the template.
   - A Fuse moved. Fuses live in `.../Fusion/Fuses`. Check the archive for one.
   - A font is missing. Use Library > Install Missing Fonts.

## A template on a timeline lost its images after installing grouped packs

This should not happen: media stays at the old paths. Check:

- The pack was replaced by the grouped version, not removed. The Trash holds
  the old copy.
- `regroup_report.json` lists `refs_already_broken` per pack. If it is above
  zero, those templates were already missing media in the vendor's pack.

To go back at once: Library > Use Original Layout for All Packs.

## Resolve does not show the packs at all

- Restart Resolve after installing. It reads templates at launch.
- Check that the packs are in
  `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Templates`.
- Resolve installed from the Mac App Store uses a sandboxed path under
  `~/Library/Containers/com.blackmagic-design.DaVinciResolveAppStore/...`.
  Pass that folder to `archive.py --templates`.

## The app says Resolve is open, but it is not

It checks for any running process with bundle id
`com.blackmagic-design.DaVinciResolve`. Quit Resolve fully (Cmd-Q) and check
Activity Monitor for a leftover process.

## "Template Library can't be opened" on first launch

The app is ad-hoc signed, not notarised. Right-click it and choose Open, or
System Settings > Privacy & Security > Open Anyway.

## archive.py says no packs found

The vendor name must match the folder inside the packs exactly, for example
`Edit/Titles/MotionVFX/...` means `--vendor MotionVFX`. List a pack to check:

```bash
unzip -l "<pack>.drfx" | head
```

## Not enough disk space

- `archive.py` needs about the unpacked size (it prints it).
- `build_dmg.sh` needs about 4x the size of the original packs.
- Copies on the same APFS volume are clones, so put the archive on the same
  drive as the Templates folder if you can, or on an external APFS drive with
  room.

## The font check lists a font as missing

`fonts.py` resolves each family and style through CoreText. A font is missing
if the Mac does not have it now. Install it from `04 Fonts/files`, or from
Template Library > Library > Install Missing Fonts. Some templates name a
style that never existed in the font; Resolve falls back to the regular style
and so does the check.
