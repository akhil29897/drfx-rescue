"""Step 5 (optional): build grouped .drfx packs, so Resolve shows
Titles > <Vendor> > <Group> > <pack> instead of one long flat list.

Template files are not edited. Each .setting (and its same-name thumbnail)
moves one folder level down, into its group. Every other file stays where it
was, so templates already on timelines still find their media. Media a moved
template points at with a relative "Setting:" path is also copied next to the
new location, so new inserts find it too.

Usage: python3 -I regroup.py "<archive>" --groups groups.json --out "<folder>" [--dry-run]

groups.json: {"vendor": "MotionVFX", "groups": {"Group name": ["pack file name without .drfx", ...]}}
Every archived pack must appear in exactly one group.
"""
import json
import os
import re
import sys
import zipfile

ROOT = sys.argv[1]
DRY = "--dry-run" in sys.argv
SRC = os.path.join(ROOT, "02 Unpacked Resolve")
def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


OUT = arg("--out") or sys.exit("--out <folder> is required")
CFG = json.load(open(arg("--groups") or sys.exit("--groups <groups.json> is required")))
GROUPS = CFG["groups"]
VENDOR = CFG.get("vendor", "MotionVFX")
REF = re.compile(r'"[Ss]etting:([^"]+)"')
THUMB_EXT = (".png", ".jpg", ".jpeg")
STORE_EXT = (".png", ".jpg", ".jpeg", ".fbx", ".mov", ".mp4")


def group_of(pack):
    for g, packs in GROUPS.items():
        if pack in packs:
            return g
    raise SystemExit(f"pack not in groups.json: {pack}")


def norm_ref(r):
    r = r.replace("\\", "/")
    return r.lstrip("/")


def plan(pack):
    """Return {new_rel: source_abs} for one pack, and stats."""
    base = os.path.join(SRC, pack)
    group = group_of(pack)
    files = {}
    for dp, _, fs in os.walk(base):
        for f in fs:
            if f == ".DS_Store":
                continue
            a = os.path.join(dp, f)
            files[os.path.relpath(a, base).replace(os.sep, "/")] = a

    settings = {r for r in files if r.endswith(".setting")}
    stems = {os.path.splitext(r)[0] for r in settings}
    moved = {}
    for r in files:
        parts = r.split("/")
        is_template = r in settings or (r.lower().endswith(THUMB_EXT) and os.path.splitext(r)[0] in stems)
        if is_template:
            assert len(parts) >= 5 and parts[0] == "Edit" and parts[2] == VENDOR, r
            moved[r] = "/".join(parts[:3] + [group] + parts[3:])

    out = {moved.get(r, r): a for r, a in files.items()}
    extra, extra_bytes, missing = 0, 0, 0
    for r in sorted(settings):
        old_dir, new_dir = os.path.dirname(r), os.path.dirname(moved[r])
        text = open(files[r], encoding="utf-8", errors="replace").read()
        for ref in {norm_ref(m) for m in REF.findall(text)}:
            if not ref or ref.endswith("/"):
                continue
            old_t = os.path.normpath(os.path.join(old_dir, ref)).replace(os.sep, "/")
            new_t = os.path.normpath(os.path.join(new_dir, ref)).replace(os.sep, "/")
            src = files.get(old_t)
            if src is None:
                # case-insensitive match, as macOS resolves it
                low = {k.lower(): v for k, v in files.items()}
                src = low.get(old_t.lower())
            if src is None:
                missing += 1          # already broken in the original pack
                continue
            if new_t.startswith(".."):
                raise SystemExit(f"{pack}: {r} points outside the pack: {ref}")
            if new_t in out:
                if os.path.realpath(out[new_t]) != os.path.realpath(src) and \
                        open(out[new_t], "rb").read() != open(src, "rb").read():
                    raise SystemExit(f"{pack}: path clash at {new_t}")
                continue
            out[new_t] = src
            extra += 1
            extra_bytes += os.path.getsize(src)
    return out, len(moved), extra, extra_bytes, missing


def main():
    packs = sorted(p for p in os.listdir(SRC) if os.path.isdir(os.path.join(SRC, p)))
    listed = [p for ps in GROUPS.values() for p in ps]
    dupes = sorted({p for p in listed if listed.count(p) > 1})
    if dupes:
        sys.exit(f"In more than one group: {dupes}")
    missing = [p for p in packs if p not in listed]
    if missing:
        sys.exit("Add these packs to a group in groups.json:\n  " + "\n  ".join(missing))
    if not DRY:
        os.makedirs(OUT, exist_ok=True)
    tot_extra = 0
    report = {}
    for pack in sorted(os.listdir(SRC)):
        if not os.path.isdir(os.path.join(SRC, pack)):
            continue
        out, nmoved, extra, extra_bytes, missing = plan(pack)
        tot_extra += extra_bytes
        report[pack] = {"group": group_of(pack), "moved": nmoved, "media_copies": extra,
                        "media_copy_mb": round(extra_bytes / 1e6, 1), "refs_already_broken": missing}
        print(f"{pack:28s} {group_of(pack):24s} moved {nmoved:4d}  media copies {extra:4d} "
              f"({extra_bytes/1e6:6.1f} MB)  already-broken refs {missing}")
        if DRY:
            continue
        dst = os.path.join(OUT, pack + ".drfx")
        tmp = dst + ".tmp"
        with zipfile.ZipFile(tmp, "w") as z:
            dirs = set()
            for rel in sorted(out):
                p = rel.split("/")
                for i in range(1, len(p)):
                    dirs.add("/".join(p[:i]) + "/")
            for d in sorted(dirs):
                z.writestr(zipfile.ZipInfo(d), b"")
            for rel, src in sorted(out.items()):
                ct = zipfile.ZIP_STORED if rel.lower().endswith(STORE_EXT) else zipfile.ZIP_DEFLATED
                z.write(src, rel, compress_type=ct)
        os.replace(tmp, dst)
    if not DRY:
        json.dump(report, open(os.path.join(os.path.dirname(OUT), "regroup_report.json"), "w"), indent=1)
    print(f"total media copies: {tot_extra/1e6:.0f} MB")


if __name__ == "__main__":
    main()
