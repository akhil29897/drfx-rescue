"""Write a starter groups.json for the packs in an archive.

    python3 -I make_groups.py "<archive>" --out my-groups.json [--base groups/motionvfx.json]

Packs listed in --base keep their group. Other packs are placed by keywords in
their name, and anything unmatched goes to "Other". Edit the result by hand:
it is plain JSON, one list of pack names per group.
"""
import json
import os
import re
import sys

RULES = [
    ("Transitions", r"transition|reveal|wipe|zoom|glitch ?trans"),
    ("Logos & Intros", r"logo|intro|opener"),
    ("Film Looks & Styles", r"style|look|analog|vcr|8mm|film ?grain|retro|vintage|restyle|grade"),
    ("Titles & Text", r"title|lower|text|typo|message|handwrit|caption|subtitle"),
    ("Creator & Social", r"tuber|reel|social|vertical|podcast|insta|tiktok|stream"),
    ("Explainers & Business", r"howto|tutorial|keynote|present|product|callout|business|board|science|workspace|infographic"),
    ("Story Themes", r"documentary|drama|journey|wedding|scrapbook|collage|music|travel|story"),
    ("Camera & Motion Tools", r"cam|movement|shake|motion|tracking"),
]


def main():
    root = os.path.abspath(sys.argv[1])
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "groups.json"
    base = json.load(open(sys.argv[sys.argv.index("--base") + 1])) if "--base" in sys.argv else {}
    cfg = json.load(open(os.path.join(root, "archive.json"))) if os.path.exists(os.path.join(root, "archive.json")) else {}
    packs = sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(root, "01 Originals", "Resolve drfx"))
                   if f.endswith(".drfx"))
    known = {p: g for g, ps in base.get("groups", {}).items() for p in ps}
    groups = {g: [] for g, _ in RULES}
    groups.update({g: [] for g in base.get("groups", {})})
    groups["Other"] = []
    for p in packs:
        g = known.get(p) or next((g for g, rx in RULES if re.search(rx, p, re.I)), "Other")
        groups[g].append(p)
    groups = {g: ps for g, ps in groups.items() if ps}
    result = {"vendor": cfg.get("vendor", base.get("vendor", "MotionVFX")),
              "display_names": {k: v for k, v in base.get("display_names", {}).items() if k in packs},
              "groups": groups}
    json.dump(result, open(out, "w"), indent=2)
    for g, ps in groups.items():
        print(f"{g} ({len(ps)}): {', '.join(ps)}")
    print(f"Wrote {out}. Check each group, move packs as you like, then run build_dmg.sh.")


if __name__ == "__main__":
    main()
