"""Step 6: fill the DMG library folder next to the grouped packs (made by regroup.py).

Usage: python3 -I make_library.py "<archive>" "<volume folder>" --groups groups.json

Writes into "<volume folder>/Library":
  Original packs/   clones of 01 Originals/Resolve drfx
  Fonts/            font files, font_map.json and any licence folders
  Previews/         one preview image per pack
  packs.json        what the Template Library app reads
  catalog.json, groups.json, baselines/, tools/check_resolve.py
"""
import collections
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def clone(src, dst):
    if os.path.exists(dst) or not os.path.exists(src):
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if subprocess.run(["cp", "-c", "-R", "-p", src, dst], capture_output=True).returncode:
        (shutil.copytree if os.path.isdir(src) else shutil.copyfile)(src, dst)


def main():
    root, vol = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    cfg = json.load(open(sys.argv[sys.argv.index("--groups") + 1]))
    lib = os.path.join(vol, "Library")
    if not os.path.isdir(os.path.join(lib, "Grouped packs")):
        sys.exit(f"Run regroup.py first: {lib}/Grouped packs is missing")

    clone(os.path.join(root, "01 Originals", "Resolve drfx"), os.path.join(lib, "Original packs"))
    clone(os.path.join(root, "04 Fonts", "files"), os.path.join(lib, "Fonts", "files"))
    clone(os.path.join(root, "04 Fonts", "Licenses"), os.path.join(lib, "Fonts", "Licenses"))
    clone(os.path.join(root, "05 Checks", "baselines"), os.path.join(lib, "baselines"))
    os.makedirs(os.path.join(lib, "tools"), exist_ok=True)
    shutil.copy2(os.path.join(HERE, "check_resolve.py"), os.path.join(lib, "tools"))
    shutil.copy2(os.path.join(root, "catalog.json"), lib)
    json.dump(cfg, open(os.path.join(lib, "groups.json"), "w"), indent=1)

    fmap = json.load(open(os.path.join(root, "04 Fonts", "font_map.json")))
    for r in fmap:
        if r.get("archived_as"):
            r["archived_as"] = "Fonts/files/" + os.path.basename(r["archived_as"])
    json.dump(fmap, open(os.path.join(lib, "Fonts", "font_map.json"), "w"), indent=1)

    catalog = json.load(open(os.path.join(root, "catalog.json")))
    by_pack = collections.defaultdict(list)
    for t in catalog:
        by_pack[t["pack"]].append(t)
    names = cfg.get("display_names", {})
    prev_dir = os.path.join(lib, "Previews")
    os.makedirs(prev_dir, exist_ok=True)
    packs = []
    for g, members in cfg["groups"].items():
        for p in members:
            ts = by_pack.get(p)
            if not ts:
                print(f"skipped (not in archive): {p}")
                continue
            cnt = collections.Counter(t["category"] for t in ts)
            thumb = next((t["thumbnail"] for t in ts if t["thumbnail"] and t["category"] == "Titles"), None) \
                or next((t["thumbnail"] for t in ts if t["thumbnail"]), None)
            prev = None
            if thumb:
                prev = p + os.path.splitext(thumb)[1].lower()
                shutil.copy2(os.path.join(root, thumb), os.path.join(prev_dir, prev))
            packs.append({
                "file": p + ".drfx", "name": names.get(p, p.replace("_", " ")), "group": g,
                "titles": cnt["Titles"], "effects": cnt["Effects"], "transitions": cnt["Transitions"],
                "fonts": sorted({f for t in ts for f in t["fonts"]}), "preview": prev,
                "original_size": os.path.getsize(os.path.join(lib, "Original packs", p + ".drfx")),
                "grouped_size": os.path.getsize(os.path.join(lib, "Grouped packs", p + ".drfx")),
            })
    idx = os.path.join(root, "index.html")
    json.dump({"vendor": cfg.get("vendor", ""), "groups": list(cfg["groups"]), "packs": packs,
               "archive_index": idx if os.path.exists(idx) else None},
              open(os.path.join(lib, "packs.json"), "w"), indent=1)

    vendor = cfg.get("vendor", "vendor")
    total = sum(p["titles"] + p["effects"] + p["transitions"] for p in packs)
    readme = open(os.path.join(HERE, "..", "assets", "Read Me First.txt")).read()
    readme = readme.replace("{VENDOR}", vendor).replace("{PACKS}", str(len(packs))) \
        .replace("{TEMPLATES}", f"{total:,}").replace("{GROUPS}", ", ".join(cfg["groups"])) \
        .replace("{EXAMPLE}", f"{list(cfg['groups'])[0]} > {packs[0]['name']}" if packs else "")
    open(os.path.join(vol, "Read Me First.txt"), "w").write(readme)
    print(f"{len(packs)} packs written to {lib}/packs.json")


if __name__ == "__main__":
    main()
