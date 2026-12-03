"""End-to-end tests on synthetic packs (tests/fixtures). No real vendor content.

    python3 -m unittest discover -s tests -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile

warnings.simplefilter("ignore", ResourceWarning)  # short-lived open() calls in assertions

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(REPO, "scripts")
FIXTURES = os.path.join(REPO, "tests", "fixtures")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, FIXTURES)
import make_fixture  # noqa: E402
from fusion_setting import parse, Table  # noqa: E402

TITLE = "Edit/Titles/Acme/Acme Titles/AcmeTitle.setting"


def run(script, *args, ok=True):
    cmd = [sys.executable, "-I", os.path.join(SCRIPTS, script), *args]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if ok and r.returncode != 0:
        raise AssertionError(f"{script} failed:\n{r.stdout}\n{r.stderr}")
    return r


class Parser(unittest.TestCase):
    def setUp(self):
        self.root = parse(open(os.path.join(FIXTURES, "AcmeTitle.setting")).read())
        self.macro = self.root["Tools"]["AcmeTitle"]

    def test_types_and_nesting(self):
        self.assertEqual(self.macro.type, "MacroOperator")
        self.assertEqual(self.macro["Tools"]["Text1"].type, "TextPlus")
        self.assertEqual(self.macro["Tools"]["Glow1"].type, "ofx.com.blackmagicdesign.resolvefx.Glow")
        self.assertEqual(self.root["ActiveTool"], "AcmeTitle")

    def test_strings_numbers_bools(self):
        text = self.macro["Inputs"]["Text"]
        self.assertEqual(text["Default"], 'Hello "world"')
        self.assertEqual(self.macro["Inputs"]["Size"]["Default"], 0.08)
        self.assertEqual(self.macro["Tools"]["Merge1"]["Inputs"]["Blend"]["Value"], -2.5)
        self.assertIs(self.macro["CtrlWZoom"], False)

    def test_keyed_and_positional_entries(self):
        keys = self.macro["Tools"]["Text1Tracking"]["KeyFrames"]
        self.assertEqual(sorted(keys), [0, 30])
        self.assertEqual(keys[0].pos[0], 1)
        clips = self.macro["Tools"]["Grain1"]["Clips"]
        self.assertIsInstance(clips.pos[0], Table)
        self.assertEqual(clips.pos[0].type, "Clip")
        self.assertEqual(clips.pos[0]["Filename"], "Setting:../media/grain.png")


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="drfx-rescue-test-")
        cls.templates = make_fixture.build(os.path.join(cls.tmp, "Templates"))
        cls.archive = os.path.join(cls.tmp, "Acme Archive")
        cls.archive_out = run("archive.py", "--out", cls.archive, "--vendor", "Acme",
                              "--templates", cls.templates).stdout
        run("extract.py", cls.archive)
        run("build_index.py", cls.archive)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # step 1
    def test_archive_takes_only_the_vendor(self):
        packs = sorted(os.listdir(os.path.join(self.archive, "01 Originals", "Resolve drfx")))
        self.assertEqual(packs, ["Acme Titles.drfx", "Acme Wipes.drfx"])
        cfg = json.load(open(os.path.join(self.archive, "archive.json")))
        self.assertEqual(cfg["vendor"], "Acme")
        self.assertEqual(cfg["templates_folder"], self.templates)

    def test_archive_copies_are_identical_and_installed_untouched(self):
        for p in ("Acme Titles.drfx", "Acme Wipes.drfx"):
            a = open(os.path.join(self.templates, p), "rb").read()
            b = open(os.path.join(self.archive, "01 Originals", "Resolve drfx", p), "rb").read()
            self.assertEqual(a, b)
        self.assertTrue(os.path.exists(os.path.join(self.templates, "Other Vendor.drfx")))

    def test_unpack_skips_macos_junk(self):
        unp = os.path.join(self.archive, "02 Unpacked Resolve", "Acme Titles")
        self.assertTrue(os.path.exists(os.path.join(unp, TITLE)))
        self.assertFalse(os.path.exists(os.path.join(unp, "__MACOSX")))

    def test_manifest_verifies(self):
        r = subprocess.run(["shasum", "-a", "256", "-c", "MANIFEST.sha256", "--quiet"],
                           cwd=self.archive, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_dry_run_copies_nothing(self):
        out = os.path.join(self.tmp, "dry")
        r = run("archive.py", "--out", out, "--vendor", "Acme", "--templates", self.templates, "--dry-run")
        self.assertIn("2 Acme packs", r.stdout)
        self.assertFalse(os.path.exists(out))

    def test_unknown_vendor_fails(self):
        r = run("archive.py", "--out", os.path.join(self.tmp, "x"), "--vendor", "Nobody",
                "--templates", self.templates, ok=False)
        self.assertNotEqual(r.returncode, 0)

    # step 2
    def test_catalog(self):
        cat = json.load(open(os.path.join(self.archive, "catalog.json")))
        self.assertEqual(sorted(c["name"] for c in cat), ["AcmeTitle", "Wipe"])
        title = next(c for c in cat if c["name"] == "AcmeTitle")
        self.assertEqual(title["fonts"], ["Helvetica Bold"])
        self.assertEqual(title["media"], ["Setting:../media/grain.png"])
        self.assertEqual(title["category"], "Titles")
        self.assertIsNotNone(title["thumbnail"])

    def test_spec_controls(self):
        spec = json.load(open(os.path.join(self.archive, "03 Template Specs", "Acme Titles", "Titles",
                                           "Acme Titles", "AcmeTitle.json")))
        c = {x["id"]: x for x in spec["controls"]}
        self.assertEqual(c["Text"]["label"], "Headline")
        self.assertEqual(c["Text"]["page"], "Text")
        self.assertEqual(c["Text"]["macro_default"], 'Hello "world"')
        self.assertEqual(c["Size"]["how"], "value")
        self.assertEqual(c["Center"]["how"], "expression")
        self.assertEqual(c["Center"]["macro_default"], [0.5, 0.5])
        self.assertEqual(c["Opacity"]["value"], -2.5)
        kinds = {n["name"]: n["kind"] for n in spec["nodes"]}
        self.assertEqual(kinds["Glow1"], "Resolve FX")
        self.assertEqual(kinds["Text1"], "Fusion")
        tracking = next(n for n in spec["nodes"] if n["name"] == "Text1")["inputs"]["Tracking"]
        self.assertEqual(tracking["how"], "connected")
        self.assertIn({"from": "Text1", "out": "Output", "to": "Merge1", "in": "Background"}, spec["edges"])
        self.assertEqual(spec["user_controls"][0]["id"], "Wobble")

    # step 4
    def test_index_written(self):
        self.assertTrue(os.path.exists(os.path.join(self.archive, "index.html")))
        self.assertTrue(os.path.exists(os.path.join(self.archive, "index", "catalog.js")))
        self.assertIn("Acme Archive", open(os.path.join(self.archive, "index.html")).read())

    # step 5
    def test_make_groups_by_keyword(self):
        out = os.path.join(self.tmp, "groups-auto.json")
        run("make_groups.py", self.archive, "--out", out)
        g = json.load(open(out))
        self.assertEqual(g["vendor"], "Acme")
        self.assertEqual(g["groups"]["Transitions"], ["Acme Wipes"])
        self.assertEqual(g["groups"]["Titles & Text"], ["Acme Titles"])

    def _groups(self, groups):
        path = os.path.join(self.tmp, "groups.json")
        json.dump({"vendor": "Acme", "groups": groups}, open(path, "w"))
        return path

    def test_regroup_keeps_templates_identical_and_media_reachable(self):
        out = os.path.join(self.tmp, "grouped", "packs")
        run("regroup.py", self.archive, "--groups",
            self._groups({"Text": ["Acme Titles"], "Moves": ["Acme Wipes"]}), "--out", out)
        z = zipfile.ZipFile(os.path.join(out, "Acme Titles.drfx"))
        names = set(z.namelist())
        new_title = "Edit/Titles/Acme/Text/Acme Titles/AcmeTitle.setting"
        self.assertIn(new_title, names)
        self.assertIn("Edit/Titles/Acme/Text/Acme Titles/AcmeTitle.png", names)
        self.assertNotIn(TITLE, names)
        original = open(os.path.join(self.archive, "02 Unpacked Resolve", "Acme Titles", TITLE), "rb").read()
        self.assertEqual(z.read(new_title), original)
        # old media path kept for timelines, new relative path added for fresh inserts
        self.assertIn("Edit/Titles/Acme/media/grain.png", names)
        self.assertIn("Edit/Titles/Acme/Text/media/grain.png", names)
        self.assertEqual(z.read("Edit/Titles/Acme/media/grain.png"), z.read("Edit/Titles/Acme/Text/media/grain.png"))
        self.assertIn("Edit/Transitions/Acme/Moves/Acme Wipes/Wipe.setting",
                      zipfile.ZipFile(os.path.join(out, "Acme Wipes.drfx")).namelist())
        report = json.load(open(os.path.join(self.tmp, "grouped", "regroup_report.json")))
        self.assertEqual(report["Acme Titles"]["media_copies"], 1)

    def test_regroup_rejects_missing_pack(self):
        r = run("regroup.py", self.archive, "--groups", self._groups({"Text": ["Acme Titles"]}),
                "--out", os.path.join(self.tmp, "bad1"), ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Acme Wipes", r.stderr)

    def test_regroup_rejects_pack_in_two_groups(self):
        r = run("regroup.py", self.archive,
                "--groups", self._groups({"A": ["Acme Titles", "Acme Wipes"], "B": ["Acme Wipes"]}),
                "--out", os.path.join(self.tmp, "bad2"), ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("more than one group", r.stderr)


@unittest.skipUnless(shutil.which("swift"), "needs Swift (Xcode Command Line Tools)")
class Fonts(unittest.TestCase):
    def test_font_map(self):
        tmp = tempfile.mkdtemp(prefix="drfx-rescue-fonts-")
        try:
            templates = make_fixture.build(os.path.join(tmp, "Templates"))
            archive = os.path.join(tmp, "A")
            run("archive.py", "--out", archive, "--vendor", "Acme", "--templates", templates)
            run("extract.py", archive)
            run("fonts.py", archive)
            fmap = json.load(open(os.path.join(archive, "04 Fonts", "font_map.json")))
            self.assertTrue(any("Helvetica" in json.dumps(v) for v in (fmap if isinstance(fmap, list) else fmap.values())))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
