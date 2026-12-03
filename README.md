# drfx-rescue

Keep your DaVinci Resolve template packs working after the company that sold
them stops supporting them.

Built for MotionVFX customers left without mInstaller or updates. It works
for any vendor that ships `.drfx` packs.

It runs on macOS as plain scripts. Nothing to sign up for, no extra installs beyond Apple's free
developer tools.

## Quick start

```bash
xcode-select --install          # once, if you don't have Apple's command line tools
git clone https://github.com/akhil29897/drfx-rescue
cd drfx-rescue
./drfx-rescue
```

It finds your Templates folder, lists the vendors in your packs, shows what it
will copy and asks before each step. Installed packs are only read, never changed.

After every Resolve update:

```bash
./drfx-rescue check "$HOME/Desktop/MotionVFX Archive"
```

No git? Download the ZIP from the green Code button on GitHub, unzip it, open
Terminal in that folder and run `python3 drfx-rescue`.

## What it does

1. **Backs up** every installed pack from one vendor, byte for byte, with a
   checksum manifest. Copies on the same drive are APFS clones, so they use
   no extra space.
2. **Takes each template apart** into a readable JSON spec. A spec lists:
   - every Inspector control and its default value
   - what each control drives inside the template
   - the fonts, expressions and media the template uses
   - the full node graph
3. **Keeps the fonts** each template uses, with a map from font name to file.
4. **Builds an offline catalog** (`index.html`). You can search it by name,
   pack, font or node type.
5. **Checks for breakage after a Resolve update.** It looks for missing node
   types, missing or changed packs, and missing fonts, and compares the
   result with a saved baseline.
6. **Regroups packs into folders inside Resolve** (optional). Titles show as
   `Titles > Vendor > Group > Pack` instead of one long list. Templates stay
   byte-identical, and existing timelines keep their media.
7. **Builds an installer disk image** with **Template Library**, a small Mac
   app that replaces mInstaller. The app can:
   - install packs grouped or in their original layout
   - install missing fonts
   - run the update check
   - move anything it replaces to the Trash

## Requirements

- macOS on Apple silicon or Intel
- Python 3.9 or later. Only the standard library is needed.
- Xcode Command Line Tools, for `swift` and `swiftc` (`xcode-select --install`). Not the full Xcode app.
- DaVinci Resolve. It only needs to be running for the update check.

## Step by step (what ./drfx-rescue runs)

```bash
cd drfx-rescue

# 1. See what would be archived (copies nothing)
python3 -I scripts/archive.py --out ~/Desktop/"MotionVFX Archive" --vendor MotionVFX --dry-run

# 2. Back up, take apart, keep fonts, build the catalog, save a Resolve baseline
scripts/rescue.sh ~/Desktop/"MotionVFX Archive" --vendor MotionVFX

# 3. Optional: propose groups, then edit the JSON by hand
python3 -I scripts/make_groups.py ~/Desktop/"MotionVFX Archive" \
  --out ~/Desktop/"MotionVFX Archive/groups.json" --base groups/motionvfx.json

# 4. Build the installer disk image
scripts/build_dmg.sh ~/Desktop/"MotionVFX Archive" ~/Desktop/"MotionVFX Archive/groups.json"

# 5. Try it on a RAM disk without touching Resolve
scripts/sandbox.sh ~/Desktop/"MotionVFX Archive/MotionVFX Library.dmg"
scripts/sandbox.sh --close
```

To install for real:

1. Quit Resolve.
2. Open the disk image and drag Template Library to Applications.
3. Install one pack and check it in Resolve.
4. Install the rest.

## After a Resolve update

Open Resolve. Then choose Template Library > Library > Check Resolve, or run:

```bash
./drfx-rescue check ~/Desktop/"MotionVFX Archive"
```

The check needs scripting turned on in Resolve: Preferences > System >
General > External scripting using > Local.

## What you get

```
MotionVFX Archive/
  01 Originals/         packs exactly as installed (+ apps or Final Cut templates if asked)
  02 Unpacked Resolve/  every pack unzipped
  03 Template Specs/    one JSON spec per template
  04 Fonts/             font files, font_map.json, licences found
  05 Checks/baselines/  what each Resolve version provided
  catalog.json          one row per template
  index.html            searchable catalog
  MANIFEST.sha256       checksums of 01 Originals
  MotionVFX Library.dmg installer (after build_dmg.sh)
```

## Scripts

| script | step |
|---|---|
| `archive.py` | back up and unpack one vendor's installed packs |
| `extract.py` | write one JSON spec per template, plus `catalog.json` |
| `fonts.py` | find and copy the font files templates use |
| `build_index.py` | build the searchable `index.html` |
| `check_resolve.py` | update check, and `--baseline` to save one |
| `make_groups.py` | starter `groups.json` from pack names |
| `regroup.py` | build grouped packs that keep timelines working |
| `make_library.py` | lay out the disk image contents |
| `build_dmg.sh` | regroup, build the app, make and verify the disk image |
| `drfx-rescue` (top folder) | guided mode: asks before each step and runs the scripts below |
| `rescue.sh` | runs archive, extract, fonts, index and baseline in one go |
| `sandbox.sh` | try the installer on a RAM disk |

`groups/motionvfx.json` holds a tested grouping of 62 MotionVFX packs into 8
groups. Packs you own that are not listed get placed by keyword.

## Docs

- [How it works](docs/how-it-works.md): the `.drfx` and `.setting` formats,
  the spec, the update check, and how regrouping keeps timelines working
- [Troubleshooting](docs/troubleshooting.md)
- [Safety and legal](docs/safety-and-legal.md)

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The tests build synthetic packs (`tests/fixtures/make_fixture.py`) and run
the whole pipeline on them. The repository contains no vendor content.

## Personal backup only

This tool backs up packs you already own on your own Mac. It does not unlock,
download or share anything. The archive and the disk image contain the
vendor's work and font makers' files: keep them to yourself.
See [Safety and legal](docs/safety-and-legal.md).

## License

MIT. This covers the code in this repository only, not any template packs or
fonts you use it with.

MotionVFX, DaVinci Resolve and Fusion are trademarks of their owners. This
project is not affiliated with or endorsed by them.
