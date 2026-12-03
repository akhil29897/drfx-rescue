"""Step 2: read every unpacked .setting and write one JSON spec per template
plus catalog.json (summary of all templates).

Usage: python3 -I extract.py "<archive root>"
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fusion_setting import parse, Table  # noqa: E402

ROOT = sys.argv[1]
UNPACKED = os.path.join(ROOT, "02 Unpacked Resolve")
SPECS = os.path.join(ROOT, "03 Template Specs")
CATEGORIES = ("Titles", "Effects", "Transitions", "Generators")
SKIP_KEYS = {"ViewInfo", "CtrlWZoom", "NameSet", "ExtentSet", "CtrlWShown", "CustomData"}


def plain(v, depth=0):
    """Table -> JSON-able value, keeping constructor type."""
    if isinstance(v, Table):
        d = {k if isinstance(k, str) else f"[{k}]": plain(x, depth + 1) for k, x in v.items()}
        if v.pos:
            d["__items"] = [plain(x, depth + 1) for x in v.pos]
        if v.type and v.type != "ordered":
            d["__type"] = v.type
        return d
    if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))):
        return str(v)
    return v


def kind_of(tool_type):
    if tool_type.startswith("ofx.com.blackmagicdesign."):
        return "Resolve FX"
    if tool_type.startswith("ofx."):
        return "Third-party OFX"
    if tool_type.startswith("Fuse."):
        return "Fuse"
    if tool_type in ("MacroOperator", "GroupOperator"):
        return "Group"
    return "Fusion"


def walk_tools(tools, parent, out):
    for name, t in tools.items():
        if not isinstance(t, Table):
            continue
        out.append((name, t, parent))
        if isinstance(t.get("Tools"), Table):
            walk_tools(t["Tools"], name, out)


def input_summary(inp):
    """Return (value, how) for one tool input."""
    if inp is None:
        return None, "Fusion default"
    if not isinstance(inp, Table):
        return plain(inp), "value"
    if "Expression" in inp:
        return inp["Expression"], "expression"
    if "SourceOp" in inp:
        return f'{inp["SourceOp"]}.{inp.get("Source", "Output")}', "connected"
    if "Value" in inp:
        return plain(inp["Value"]), "value"
    return None, "Fusion default"


def spec_for(path, pack):
    rel = os.path.relpath(path, os.path.join(UNPACKED, pack))
    parts = rel.split(os.sep)
    category = next((p for p in parts if p in CATEGORIES), "Other")
    name = os.path.splitext(parts[-1])[0]
    group = parts[-2] if len(parts) > 1 else ""
    text = open(path, encoding="utf-8", errors="replace").read()
    root = parse(text)

    tools = []
    walk_tools(root["Tools"], None, tools)
    by_name = {n: t for n, t, _ in tools}
    animated_types = {"BezierSpline", "PolyPath", "XYPath", "Path", "KeyStretcherMod"}

    top = next(((n, t) for n, t in root["Tools"].items()
                if isinstance(t, Table) and t.type in ("MacroOperator", "GroupOperator")), (None, None))

    controls = []
    if top[1] is not None and isinstance(top[1].get("Inputs"), Table):
        for cid, ii in top[1]["Inputs"].items():
            if not isinstance(ii, Table):
                continue
            src_op, src = ii.get("SourceOp"), ii.get("Source")
            tool = by_name.get(src_op)
            val, how = (None, "Fusion default")
            uc = None
            if tool is not None:
                inp = (tool.get("Inputs") or {}).get(src)
                val, how = input_summary(inp)
                if how == "connected" and inp.get("SourceOp") in by_name and \
                        by_name[inp["SourceOp"]].type in animated_types:
                    how = "animated"
                ucs = tool.get("UserControls")
                if isinstance(ucs, Table) and isinstance(ucs.get(src), Table):
                    uc = plain(ucs[src])
            controls.append({
                "id": cid,
                "label": ii.get("Name") or (uc or {}).get("LINKS_Name") or src,
                "page": ii.get("Page", ""),
                "tool": src_op, "input": src,
                "macro_default": plain(ii.get("Default", [ii.get("DefaultX"), ii.get("DefaultY")]
                                       if "DefaultX" in ii else None)),
                "value": val, "how": how,
                "user_control": uc,
            })

    outputs = []
    if top[1] is not None and isinstance(top[1].get("Outputs"), Table):
        for oid, io in top[1]["Outputs"].items():
            if isinstance(io, Table):
                outputs.append({"id": oid, "tool": io.get("SourceOp"), "output": io.get("Source")})

    nodes, edges, fonts, exprs, media, ucontrols = [], [], [], [], [], []
    for n, t, parent in tools:
        ttype = t.type or "?"
        inputs = t.get("Inputs") if isinstance(t.get("Inputs"), Table) else Table()
        set_inputs = {}
        for k, inp in inputs.items():
            v, how = input_summary(inp)
            set_inputs[k] = {"how": how, "value": v}
            if isinstance(inp, Table):
                if "SourceOp" in inp:
                    edges.append({"from": inp["SourceOp"], "out": inp.get("Source", "Output"), "to": n, "in": k})
                if "Expression" in inp:
                    exprs.append({"tool": n, "input": k, "expression": inp["Expression"]})
        nodes.append({
            "name": n, "type": ttype, "kind": kind_of(ttype), "parent": parent,
            "passthrough": bool(t.get("PassThrough", False)),
            "inputs": set_inputs,
            "pos": plain(t.get("ViewInfo", {}).get("Pos")) if isinstance(t.get("ViewInfo"), Table) else None,
        })
        if "Font" in inputs:
            fv, _ = input_summary(inputs["Font"])
            sv, _ = input_summary(inputs.get("Style"))
            tv, _ = input_summary(inputs.get("StyledText"))
            fonts.append({"tool": n, "family": fv, "style": sv, "text": tv if isinstance(tv, str) else None})
        for k in ("Clip", "Filename", "LUTFile", "ImportFile", "FileName", "MeshFile", "FBXFile"):
            for src in (t, inputs):
                v = src.get(k) if isinstance(src, Table) else None
                if isinstance(v, Table):
                    v, _ = input_summary(v)
                if isinstance(v, str) and v:
                    media.append({"tool": n, "field": k, "file": v})
        if isinstance(t.get("Clips"), Table):
            for c in t["Clips"].pos + list(t["Clips"].values()):
                if isinstance(c, Table) and isinstance(c.get("Filename"), str):
                    media.append({"tool": n, "field": "Clip", "file": c["Filename"]})
        if isinstance(t.get("UserControls"), Table):
            for k, uc in t["UserControls"].items():
                if isinstance(uc, Table):
                    ucontrols.append({"tool": n, "id": k, **{x: plain(y) for x, y in uc.items()
                                                             if isinstance(x, str)}})

    thumb = None
    for ext in (".png", ".jpg", ".jpeg"):
        cand = os.path.splitext(path)[0] + ext
        if os.path.exists(cand):
            thumb = os.path.relpath(cand, ROOT)
            break

    return {
        "pack": pack, "category": category, "group": group, "name": name,
        "file": os.path.relpath(path, ROOT), "thumbnail": thumb,
        "macro_name": top[0], "macro_type": top[1].type if top[1] is not None else None,
        "controls": controls, "outputs": outputs,
        "fonts": fonts, "expressions": exprs, "media": media, "user_controls": ucontrols,
        "nodes": nodes, "edges": edges,
        "tool_types": sorted({nd["type"] for nd in nodes}),
    }


def main():
    catalog = []
    for pack in sorted(os.listdir(UNPACKED)):
        pdir = os.path.join(UNPACKED, pack)
        if not os.path.isdir(pdir):
            continue
        for dp, _, fs in os.walk(pdir):
            for f in sorted(fs):
                if not f.endswith(".setting"):
                    continue
                s = spec_for(os.path.join(dp, f), pack)
                rel = os.path.join(pack, s["category"], s["group"], s["name"] + ".json")
                out = os.path.join(SPECS, rel)
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with open(out, "w") as fh:
                    json.dump(s, fh, indent=1, ensure_ascii=False)
                catalog.append({
                    "pack": s["pack"], "category": s["category"], "group": s["group"], "name": s["name"],
                    "file": s["file"], "spec": os.path.relpath(out, ROOT), "thumbnail": s["thumbnail"],
                    "controls": len(s["controls"]), "nodes": len(s["nodes"]),
                    "fonts": sorted({f"{f['family']} {f['style'] or ''}".strip() for f in s["fonts"]
                                     if isinstance(f["family"], str)}),
                    "tool_types": s["tool_types"],
                    "media": sorted({m["file"] for m in s["media"]}),
                    "expressions": len(s["expressions"]),
                })
    with open(os.path.join(ROOT, "catalog.json"), "w") as fh:
        json.dump(catalog, fh, indent=1, ensure_ascii=False)
    print(len(catalog), "templates")


if __name__ == "__main__":
    main()
