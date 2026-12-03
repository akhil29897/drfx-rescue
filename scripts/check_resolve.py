"""Check installed template packs against an archive or DMG library, and
against the running DaVinci Resolve. Run it after every Resolve update.

    python3 check_resolve.py --archive "<archive>"   # check from an archive folder
    python3 check_resolve.py                         # inside a DMG library (Library/tools/)
    add --baseline to save this Resolve as a known-good baseline

Read-only: it never changes Resolve, the project or installed files.
"""
import datetime
import glob
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.expanduser(sys.argv[sys.argv.index("--archive") + 1])) \
    if "--archive" in sys.argv else os.path.dirname(HERE)
_cfg = os.path.join(ROOT, "archive.json")
INSTALLED = os.environ.get("TL_TARGET") or \
    (json.load(open(_cfg)).get("templates_folder") if os.path.exists(_cfg) else None) or \
    os.path.expanduser("~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Templates")
USER_DIR = os.path.expanduser("~/Library/Application Support/Template Library")
MODULES = "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules"


def first(*paths):
    return next((p for p in paths if os.path.exists(p)), None)


ORIG = first(os.path.join(ROOT, "Original packs"), os.path.join(ROOT, "01 Originals", "Resolve drfx"))
GROUPED = first(os.path.join(ROOT, "Grouped packs"),
                *glob.glob(os.path.join(ROOT, "build", "*", "Library", "Grouped packs")))
CATALOG = first(os.path.join(ROOT, "catalog.json"))
FONTMAP = first(os.path.join(ROOT, "Fonts", "font_map.json"), os.path.join(ROOT, "04 Fonts", "font_map.json"))
BASELINE_DIRS = [d for d in (os.path.join(ROOT, "baselines"), os.path.join(ROOT, "05 Checks", "baselines"),
                             os.path.join(USER_DIR, "baselines")) if os.path.isdir(d)]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_tools():
    sys.path.insert(0, MODULES)
    try:
        import DaVinciResolveScript as dvr
        r = dvr.scriptapp("Resolve")
        if not r:
            return None, None
        regs = r.Fusion().GetRegList(1) or {}
        ids = sorted({reg.GetAttrs().get("REGS_ID") for reg in regs.values()} - {None})
        return r.GetVersionString(), ids
    except Exception as e:  # Resolve closed or scripting off
        print("Resolve not reachable:", e)
        return None, None


def main():
    lines = []
    say = lines.append
    catalog = json.load(open(CATALOG))
    version, tools = resolve_tools()
    say(f"Template library check, {datetime.datetime.now():%Y-%m-%d %H:%M}")
    say(f"Resolve: {version or 'not open, so the node check was skipped. Open Resolve and run again.'}")

    if tools is not None:
        have = set(tools)
        missing = {}
        for t in catalog:
            for tt in t["tool_types"]:
                if tt not in have:
                    missing.setdefault(tt, []).append(f'{t["pack"]} / {t["name"]}')
        say("")
        say(f"[Nodes] {len(missing)} node types used by templates are missing in this Resolve")
        for tt, users in sorted(missing.items()):
            say(f"  {tt}: {len(users)} templates, e.g. {', '.join(users[:3])}")

        bases = sorted(f for d in BASELINE_DIRS for f in glob.glob(os.path.join(d, "*.json")))
        if bases:
            base = json.load(open(max(bases, key=os.path.getmtime)))
            gone = sorted(set(base["tools"]) - have)
            new = sorted(have - set(base["tools"]))
            say(f"[Nodes] compared with Resolve {base['version']}: {len(gone)} removed, {len(new)} added")
            for g in gone:
                say(f"  removed: {g}")
            for n in new:
                say(f"  added:   {n}")
        if "--baseline" in sys.argv:
            d = os.path.join(USER_DIR, "baselines")
            os.makedirs(d, exist_ok=True)
            out = os.path.join(d, f"resolve-{version}.json")
            json.dump({"version": version, "date": f"{datetime.date.today()}", "tools": tools},
                      open(out, "w"), indent=1)
            say(f"[Nodes] baseline saved: {out}")

    say("")
    counts = {"original layout": 0, "grouped": 0}
    changed, gone = [], []
    for f in sorted(glob.glob(os.path.join(ORIG, "*.drfx"))):
        name = os.path.basename(f)
        inst = os.path.join(INSTALLED, name)
        grp = os.path.join(GROUPED, name) if GROUPED else None
        if not os.path.exists(inst):
            gone.append(name)
            continue
        size = os.path.getsize(inst)
        h = None
        for label, ref in (("original layout", f), ("grouped", grp)):
            if ref and os.path.exists(ref) and os.path.getsize(ref) == size:
                h = h or sha256(inst)
                if h == sha256(ref):
                    counts[label] += 1
                    break
        else:
            changed.append(name)
    say(f"[Packs] {counts['grouped']} grouped, {counts['original layout']} in original layout, "
        f"{len(gone)} not installed, {len(changed)} differ from the library")
    for g in gone:
        say(f"  not installed: {g}")
    for c in changed:
        say(f"  differs: {c}")

    say("")
    fmap = json.load(open(FONTMAP))
    lost = [r for r in fmap if r.get("file") and not os.path.exists(r["file"])]
    never = [r for r in fmap if not r.get("file")]
    say(f"[Fonts] {len(lost)} font files used by templates are not at their original place")
    for r in lost[:40]:
        say(f"  {r['family']} {r['style']}")
    if lost:
        say("  Use Install Missing Fonts in Template Library.")
    if never:
        say("[Fonts] never installed on the source Mac: " + ", ".join(sorted({r['family'] for r in never})))

    rep_dir = os.path.join(USER_DIR, "Checks")
    os.makedirs(rep_dir, exist_ok=True)
    report = os.path.join(rep_dir, f"check {datetime.datetime.now():%Y-%m-%d %H%M%S}.txt")
    open(report, "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nReport saved: {report}")


if __name__ == "__main__":
    main()
