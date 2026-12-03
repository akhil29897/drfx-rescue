"""Build a fake Resolve Templates folder with synthetic packs (no real vendor content).

    python3 -I make_fixture.py <folder>

Acme Titles.drfx    Edit/Titles/Acme/Acme Titles/AcmeTitle.setting (+ .png), media at Edit/Titles/Acme/media/grain.png
Acme Wipes.drfx     Edit/Transitions/Acme/Acme Wipes/Wipe.setting
Other Vendor.drfx   Edit/Titles/SomeoneElse/... (must be ignored when --vendor Acme)
"""
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x35\x81\x84\x00\x00\x00\x00IEND\xaeB`\x82")
WIPE = '{ Tools = ordered() { Wipe = GroupOperator { Inputs = ordered() { }, Tools = ordered() { ' \
       'Dissolve1 = Dissolve { Inputs = { Mix = Input { Value = 0.5, }, }, }, }, }, }, }\n'


def pack(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)


def build(folder):
    os.makedirs(folder, exist_ok=True)
    title = open(os.path.join(HERE, "AcmeTitle.setting"), "rb").read()
    pack(os.path.join(folder, "Acme Titles.drfx"), {
        "Edit/Titles/Acme/Acme Titles/AcmeTitle.setting": title,
        "Edit/Titles/Acme/Acme Titles/AcmeTitle.png": PNG,
        "Edit/Titles/Acme/media/grain.png": PNG + b"grain",
        "__MACOSX/._junk": b"x",
    })
    pack(os.path.join(folder, "Acme Wipes.drfx"), {
        "Edit/Transitions/Acme/Acme Wipes/Wipe.setting": WIPE,
    })
    pack(os.path.join(folder, "Other Vendor.drfx"), {
        "Edit/Titles/SomeoneElse/Pack/T.setting": WIPE,
    })
    return folder


if __name__ == "__main__":
    build(sys.argv[1])
