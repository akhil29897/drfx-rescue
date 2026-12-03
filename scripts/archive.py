"""Step 1: back up every installed .drfx pack from one vendor and unpack it.

    python3 -I archive.py --out ~/Desktop/"MotionVFX Archive" [--vendor MotionVFX]
                          [--motion-templates] [--extra /Applications/motionVFX ...]

Read-only on the source side: installed packs are copied, never moved or changed.
Copies are APFS clones (cp -c) where possible, so they take no extra disk space
on the same volume. Writes:

  01 Originals/Resolve drfx/        the packs, byte for byte
  01 Originals/Final Cut Motion Templates/   (with --motion-templates)
  01 Originals/Extra/               anything passed with --extra (apps, app data)
  02 Unpacked Resolve/<pack>/       every pack unzipped
  archive.json                      settings the later steps read
  MANIFEST.sha256                   checksums of 01 Originals
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile

TEMPLATES = os.path.expanduser(
    "~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Templates")
MOTION = os.path.expanduser("~/Movies/Motion Templates.localized")


def clone(src, dst):
    """Copy as an APFS clone when possible, else a normal copy."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if subprocess.run(["cp", "-c", "-R", "-p", src, dst], capture_output=True).returncode == 0:
        return
    if os.path.isdir(src):
        shutil.copytree(src, dst, symlinks=True, dirs_exist_ok=True)
    else:
        shutil.copyfile(src, dst)


def vendor_packs(templates, vendor):
    """Installed .drfx files that contain Edit/<category>/<vendor>/..."""
    found = []
    for root, _, files in os.walk(templates):
        for f in files:
            if not f.lower().endswith(".drfx"):
                continue
            p = os.path.join(root, f)
            try:
                names = zipfile.ZipFile(p).namelist()
            except zipfile.BadZipFile:
                print(f"skipped (not a valid zip): {p}")
                continue
            if any(n.split("/")[2:3] == [vendor] for n in names if n.startswith("Edit/")):
                found.append(p)
    return sorted(found)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def free_gb(path):
    st = os.statvfs(path)
    return st.f_bavail * st.f_frsize / 1e9


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="archive folder to create")
    ap.add_argument("--vendor", default="MotionVFX", help="vendor folder name inside the packs")
    ap.add_argument("--templates", default=TEMPLATES, help="Resolve Fusion Templates folder")
    ap.add_argument("--motion-templates", action="store_true",
                    help="also copy the vendor's Final Cut/Motion templates (m* folders for MotionVFX)")
    ap.add_argument("--motion-prefix", default="m", help="folder prefix for --motion-templates")
    ap.add_argument("--extra", nargs="*", default=[], help="extra files or folders to keep (apps, app data)")
    ap.add_argument("--dry-run", action="store_true", help="list what would be archived, copy nothing")
    a = ap.parse_args()

    out = os.path.abspath(os.path.expanduser(a.out))
    packs = vendor_packs(a.templates, a.vendor)
    if not packs:
        sys.exit(f"No installed .drfx packs contain a '{a.vendor}' folder in {a.templates}")
    total = sum(os.path.getsize(p) for p in packs)
    unpacked = sum(sum(i.file_size for i in zipfile.ZipFile(p).infolist()) for p in packs)
    print(f"{len(packs)} {a.vendor} packs, {total/1e9:.2f} GB packed, {unpacked/1e9:.2f} GB unpacked")
    for p in packs:
        print("  " + os.path.basename(p))
    if a.dry_run:
        return
    os.makedirs(out, exist_ok=True)
    need = unpacked / 1e9 + 0.5
    if free_gb(out) < need:
        sys.exit(f"Only {free_gb(out):.1f} GB free; unpacking needs about {need:.1f} GB. Free space first.")

    orig = os.path.join(out, "01 Originals", "Resolve drfx")
    for p in packs:
        dst = os.path.join(orig, os.path.basename(p))
        if os.path.exists(dst):
            raise SystemExit(f"Two packs share the file name {os.path.basename(p)}; archive them separately.")
        clone(p, dst)

    if a.motion_templates and os.path.isdir(MOTION):
        for kind in sorted(os.listdir(MOTION)):
            kdir = os.path.join(MOTION, kind)
            if not os.path.isdir(kdir):
                continue
            for d in sorted(os.listdir(kdir)):
                if d.startswith(a.motion_prefix):
                    clone(os.path.join(kdir, d),
                          os.path.join(out, "01 Originals", "Final Cut Motion Templates",
                                       kind.replace(".localized", ""), d))

    for x in a.extra:
        x = os.path.expanduser(x)
        if os.path.exists(x):
            clone(x, os.path.join(out, "01 Originals", "Extra", os.path.basename(x.rstrip("/"))))
        else:
            print(f"not found, skipped: {x}")

    unp = os.path.join(out, "02 Unpacked Resolve")
    for p in packs:
        name = os.path.splitext(os.path.basename(p))[0]
        with zipfile.ZipFile(os.path.join(orig, os.path.basename(p))) as z:
            for info in z.infolist():
                n = info.filename
                if n.startswith("__MACOSX/") or n.endswith(".DS_Store") or ".." in n.split("/"):
                    continue
                z.extract(info, os.path.join(unp, name))

    lines = []
    for root, _, files in os.walk(os.path.join(out, "01 Originals")):
        for f in sorted(files):
            if f == ".DS_Store":
                continue
            fp = os.path.join(root, f)
            if os.path.islink(fp):
                continue
            lines.append(f"{sha256(fp)}  {os.path.relpath(fp, out)}")
    with open(os.path.join(out, "MANIFEST.sha256"), "w") as fh:
        fh.write("\n".join(sorted(lines, key=lambda l: l[66:])) + "\n")

    json.dump({"vendor": a.vendor, "created": f"{datetime.date.today()}", "templates_folder": a.templates,
               "packs": [os.path.basename(p) for p in packs]},
              open(os.path.join(out, "archive.json"), "w"), indent=1)
    print(f"Archived to {out}")
    print("Check later with:  cd <archive> && shasum -a 256 -c MANIFEST.sha256 --quiet")


if __name__ == "__main__":
    main()
