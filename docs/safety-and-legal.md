# Safety and legal

## What this is for

drfx-rescue is for people who bought template packs and want to keep them
working after the vendor stops supporting them. It makes a personal backup of
packs already installed on your own Mac.

## What it does not do

- It does not download packs, unlock packs you did not buy, or bypass any
  licence or activation.
- It does not modify vendor apps or plug-ins. If you pass them with `--extra`,
  they are copied as they are.
- It does not upload anything anywhere.

The Fusion macros inside a `.drfx` are plain text that Resolve reads without
any licence check. Reading them to understand and repair your own copy is the
point of this project.

## What you must not do with the output

The archive, the grouped packs and the disk image contain the vendor's
templates, previews and media, and font files owned by their makers. They are
for your own use on your own machines. Do not share, sell or upload them.

Font licences vary. Some fonts bundled with template packs are free to use,
others are licensed only with the pack. `04 Fonts/Licenses` keeps any licence
files found next to the fonts.

## Safety rules the scripts follow

- Backing up is read-only on the installed side. Copies are APFS clones where
  possible.
- Nothing changes installed packs while Resolve is open.
- Replaced or removed packs go to the Trash.
- Template files are never edited. Tests check that grouped templates are
  byte-identical to the originals.
- Every step checks free disk space first.
- `MANIFEST.sha256` lets you verify the backup at any time:

  ```bash
  cd "<archive>" && shasum -a 256 -c MANIFEST.sha256 --quiet
  ```

## Contributing

Never commit vendor content to this repository: no `.drfx`, `.setting`,
preview or font files from real packs. Tests use synthetic packs built by
`tests/fixtures/make_fixture.py`.
