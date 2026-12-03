"""Step 3: find every font the templates use, locate its file on this Mac and keep a copy.

    python3 -I fonts.py "<archive>"

Reads 03 Template Specs (from extract.py). Writes:
  04 Fonts/files/        one copy of each font file used
  04 Fonts/font_map.json family + style -> original file, archived copy
Fonts used by templates but not installed on this Mac are listed as missing.
Font licences are the font makers'. Keep the copies for your own reinstall.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    root = os.path.abspath(sys.argv[1])
    catalog = json.load(open(os.path.join(root, "catalog.json")))
    pairs = set()
    for t in catalog:
        for f in json.load(open(os.path.join(root, t["spec"])))["fonts"]:
            fam, sty = f["family"], f["style"]
            if not isinstance(fam, str) or "." in fam and fam.split(".")[-1] == "Value":
                continue  # linked to another control, not a font name
            sty = sty if isinstance(sty, str) and not sty.startswith("Text(") else "Regular"
            pairs.add((fam, sty))
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
        json.dump(sorted(pairs), tf)
    res = subprocess.run(["swift", os.path.join(HERE, "find_fonts.swift"), tf.name],
                         capture_output=True, text=True)
    os.unlink(tf.name)
    if res.returncode:
        sys.exit("find_fonts.swift failed (needs Xcode Command Line Tools):\n" + res.stderr[-2000:])
    rows = json.loads(res.stdout)
    dest = os.path.join(root, "04 Fonts", "files")
    os.makedirs(dest, exist_ok=True)
    for r in rows:
        if not r.get("file"):
            continue
        dst = os.path.join(dest, os.path.basename(r["file"]))
        if not os.path.exists(dst):
            if subprocess.run(["cp", "-c", "-p", r["file"], dst], capture_output=True).returncode:
                shutil.copyfile(r["file"], dst)  # system fonts carry flags cp -p cannot set
        r["archived_as"] = os.path.relpath(dst, root)
    json.dump(rows, open(os.path.join(root, "04 Fonts", "font_map.json"), "w"), indent=1)
    missing = sorted({r["family"] for r in rows if not r.get("file")})
    print(f"{len(rows)} font styles, {len(os.listdir(dest))} files kept")
    if missing:
        print("Not installed on this Mac (templates fall back to another font): " + ", ".join(missing))


if __name__ == "__main__":
    main()
