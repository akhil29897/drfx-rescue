# How it works

## What a .drfx is

A `.drfx` file is a plain zip. DaVinci Resolve reads it from
`~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Templates`
and shows what is inside the `Edit` folder in the Effects library:

```
Edit/
  Titles/<Vendor>/<Pack>/My Title.setting     the template (a Fusion macro)
  Titles/<Vendor>/<Pack>/My Title.png         its thumbnail (same name)
  Titles/<Vendor>/media/grain.png             media the macro loads
  Effects/<Vendor>/...
  Transitions/<Vendor>/...
```

The folder path under `Titles`, `Effects` or `Transitions` becomes the folder
path in Resolve. That is why regrouping only has to move files.

## What a .setting is

A `.setting` file is a Fusion macro saved as text in Lua table syntax:

```lua
{
  Tools = ordered() {
    MyTitle = MacroOperator {
      Inputs = ordered() {
        Text = InstanceInput { SourceOp = "Text1", Source = "StyledText", Name = "Headline", Default = "Hello" },
      },
      Tools = ordered() {
        Text1 = TextPlus { Inputs = { Font = Input { Value = "Helvetica" }, ... } },
        Grain = Loader { Clips = { Clip { Filename = "Setting:../media/grain.png" } } },
      },
    },
  },
}
```

- `MacroOperator` or `GroupOperator` is the template. Its `Inputs` are the
  controls the Inspector shows. Each one points at an input of a node inside
  (`SourceOp` and `Source`).
- Nodes inside are stock Fusion tools (`TextPlus`, `Merge`, `Transform`...),
  Resolve FX (`ofx.com.blackmagicdesign.*`), third-party OFX (`ofx.*`) or
  Fuses (`Fuse.*`).
- A node input is a value (`Value = ...`), an expression (`Expression = "..."`),
  a connection to another node (`SourceOp = ...`) or an animation curve
  (a connection to a `BezierSpline`, `XYPath` or similar).

`scripts/fusion_setting.py` is a small parser for this format. It keeps the
constructor type of each table (`TextPlus`, `Input`, `Clip`...), keyed entries
(`[0] = {...}`) and positional entries. `scripts/extract.py` walks the result
and writes one JSON spec per template.

## The spec

Each spec in `03 Template Specs` records:

| field | what it holds |
|---|---|
| `controls` | every published control: label, Inspector page, node and input it drives, the macro default, the value set inside, and how it is set (value, expression, connected, animated, Fusion default) |
| `nodes` | every node with type, kind (Fusion, Resolve FX, Third-party OFX, Fuse, Group), parent group and all set inputs |
| `edges` | every connection between nodes |
| `fonts` | font family, style and sample text of every text node |
| `expressions` | every expression, with node and input |
| `media` | every file the template loads (images, clips, LUTs, 3D models) |
| `user_controls` | custom sliders, menus and buttons added to nodes |
| `tool_types` | every node type used, the list the update check compares |

## The update check

`check_resolve.py` asks a running Resolve which node types it has
(`fusion.GetRegList(1)` through the scripting API, read-only) and compares:

1. every `tool_types` entry across all templates against what Resolve has,
2. what Resolve has now against the saved baseline of an earlier version,
3. the packs installed against the archived originals (missing or changed),
4. the fonts the templates use against the fonts on the Mac.

Baselines are JSON files named by Resolve version. Save one each time Resolve
works well, so the next update has something to compare against.

## Regrouping without breaking timelines

The goal: Resolve shows `Titles > <Vendor> > <Group> > <Pack>` instead of one
long list, and templates already on timelines keep working.

Resolve stores a template on a timeline by its path, and a template finds its
media with paths like `Setting:../media/grain.png`. `Setting:` means "relative
to the folder this .setting file is in". So:

- If the `.setting` moves one folder down, its relative paths now point one
  folder down too, at a place where nothing is.
- If the media moves with it, templates already on timelines (which carry the
  old resolved path) lose their media.

`regroup.py` does both halves:

1. Each `.setting` and its same-name thumbnail moves one level down, into
   `Edit/<Category>/<Vendor>/<Group>/...`. The file itself is not edited; its
   bytes stay identical.
2. Every other file stays at its old path, so existing timelines still find it.
3. For each `Setting:` path in each moved template, the media is also copied
   to the place that path now resolves to. New inserts find it there.

It stops if a pack is missing from the groups, is in two groups, has a path
that would leave the pack, or if two different files would land on the same
path. Media refs that were already broken in the original pack are counted
and left alone.

The cost is the size of the copied media inside the grouped packs. On APFS the
originals in the library are clones, so they cost nothing.

## The library and the app

`make_library.py` lays out the disk image:

```
<Vendor> Library/
  Template Library.app
  Applications -> /Applications
  Read Me First.txt
  Library/
    packs.json          what the app reads: groups, packs, counts, fonts
    Grouped packs/      from regroup.py
    Original packs/     clones of the archived originals
    Fonts/              font files the templates use
    Previews/           one thumbnail per pack
    baselines/          Resolve baselines
    check_resolve.py, catalog.json, groups.json
```

The app (`app/TemplateLibrary.swift`, SwiftUI, built with `swiftc`, no Xcode
project) finds `Library/packs.json` on any mounted volume, or a folder you
choose. It:

- installs a pack grouped or in its original layout, one by one or all at once,
- installs the fonts that are missing,
- runs the update check and saves baselines,
- refuses to change anything while Resolve is open (checked by bundle id),
- moves every replaced or removed pack to the Trash.

For testing, `TL_TARGET` and `TL_FONTS_TARGET` point it at other folders, and
`TL_IGNORE_RESOLVE=1` (honoured only together with `TL_TARGET`) lets it run
while Resolve is open. `scripts/sandbox.sh` sets these up on a RAM disk.
