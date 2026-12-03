"""Step 4: build index.html, a searchable offline catalog of every template.

Writes index/catalog.js and one index/detail/<n>.js per template (loaded on
click with a script tag, so the page works from file:// with no server).
"""
import json
import os
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDX = os.path.join(ROOT, "index")


def pretty(v):
    """Readable form of a parsed value: points as "x, y", wrapped values unwrapped."""
    if v is None:
        return ""
    if isinstance(v, dict):
        keys = set(v) - {"__type"}
        if keys == {"__items"}:
            return ", ".join(pretty(x) for x in v["__items"])
        if "Value" in v and keys <= {"Value", "__items"}:
            return pretty(v["Value"])
    if isinstance(v, list):
        return ", ".join(pretty(x) for x in v)
    if isinstance(v, str):
        return v
    return json.dumps(v, ensure_ascii=False)


def short(v, n=160):
    s = pretty(v)
    return s if len(s) <= n else s[:n] + "…"


def main():
    catalog = json.load(open(os.path.join(ROOT, "catalog.json")))
    if os.path.isdir(IDX):
        shutil.rmtree(IDX)
    os.makedirs(os.path.join(IDX, "detail"))
    rows = []
    for i, c in enumerate(catalog):
        s = json.load(open(os.path.join(ROOT, c["spec"])))
        detail = {
            "file": s["file"], "spec": c["spec"], "macro": s["macro_name"],
            "controls": [[k["label"], k["page"], f'{k["tool"]}.{k["input"]}', short(k["macro_default"]),
                          short(k["value"]), k["how"]] for k in s["controls"]],
            "fonts": [[f["family"], f["style"], f["tool"], short(f["text"], 60)] for f in s["fonts"]],
            "expressions": [[e["tool"], e["input"], e["expression"]] for e in s["expressions"]],
            "media": [[m["tool"], m["file"]] for m in s["media"]],
            "nodes": [[n["name"], n["type"], n["kind"], n["parent"] or ""] for n in s["nodes"]],
            "edges": [[e["from"], e["out"], e["to"], e["in"]] for e in s["edges"]],
        }
        with open(os.path.join(IDX, "detail", f"{i}.js"), "w") as fh:
            fh.write("window.__detail(" + json.dumps(detail, ensure_ascii=False, separators=(",", ":")) + ");")
        rows.append([c["pack"], c["category"], c["group"], c["name"], c["thumbnail"], c["controls"],
                     c["nodes"], c["fonts"], c["expressions"],
                     [t for t in c["tool_types"] if t.startswith(("ofx.", "Fuse."))]])
    with open(os.path.join(IDX, "catalog.js"), "w") as fh:
        fh.write("window.CATALOG=" + json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + ";")
    vendor = "Template"
    cfg = os.path.join(ROOT, "archive.json")
    if os.path.exists(cfg):
        vendor = json.load(open(cfg)).get("vendor", vendor)
    page = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "index.html")).read()
    open(os.path.join(ROOT, "index.html"), "w").write(page.replace("MotionVFX Archive", f"{vendor} Archive"))
    print(len(rows), "templates indexed. Open index.html")


if __name__ == "__main__":
    main()
