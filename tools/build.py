"""Builds the site that Kodi installs Hazza from: python tools/build.py

Checks the add-ons, then writes docs/ (served by GitHub Pages) from src/. To release a change, raise the version in
that add-on's addon.xml, run this, commit and push. Kodi finds the update by itself.
"""
import hashlib
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "src", ROOT / "docs"
IDS = ("repository.hazza", "script.hazza.helper", "skin.hazza")
SKIP = {"__pycache__", "Thumbs.db", ".DS_Store"}


def files(folder):
    return sorted(p for p in folder.rglob("*") if p.is_file() and not SKIP & set(p.parts))


def check():
    """Problems that Windows forgives and the Fire TV doesn't."""
    bad, skin = [], SRC / "skin.hazza"
    for path in files(SRC):
        if path.suffix == ".xml":
            try:
                ET.parse(path)
            except ET.ParseError as error:
                bad.append(f"{path.relative_to(SRC)}: {error}")
    names = {p.relative_to(skin).as_posix() for p in files(skin)}
    for path in files(skin / "xml"):
        text = path.read_text(encoding="utf-8")
        wanted = {"media/" + m for m in re.findall(r">(hazza/[\w.-]+\.png)<", text)}
        wanted |= {"xml/" + m for m in re.findall(r'<include file="([^"$]+)"', text)}
        if path.name == "Font.xml":
            wanted |= {"fonts/" + m for m in re.findall(r"<filename>([^<]+)</filename>", text) if m.lower() != "arial.ttf"}
        bad += [f"{path.name}: {name} is missing, or its capitals differ" for name in sorted(wanted - names)]
    return bad


def digest(path):
    path.with_name(path.name + ".sha256").write_text(hashlib.sha256(path.read_bytes()).hexdigest(), encoding="ascii")


def pack(addon):
    root = ET.parse(SRC / addon / "addon.xml").getroot()
    folder, name = OUT / addon, f"{addon}-{root.get('version')}.zip"
    folder.mkdir(parents=True)
    with zipfile.ZipFile(folder / name, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in files(SRC / addon):
            # A fixed date, so the same files always give the same zip
            entry = zipfile.ZipInfo(path.relative_to(SRC).as_posix(), (2026, 1, 1, 0, 0, 0))
            entry.compress_type, entry.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(entry, path.read_bytes())
    digest(folder / name)
    for art in root.iterfind(".//assets/*"):  # shown in Kodi before anything is installed
        (folder / art.text).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SRC / addon / art.text, folder / art.text)
    print(name, f"{(folder / name).stat().st_size / 1e6:.2f} MB")
    return folder / name


def main():
    bad = check()
    if bad:
        sys.exit("Not built:\n" + "\n".join(bad))
    # Kodi can go on using an old list of versions for a day. If the zip it names is gone, it says "Update failed".
    released = {p.relative_to(OUT): p.read_bytes() for a in IDS for p in (OUT / a).glob(f"{a}-*.zip*")}
    if OUT.exists():
        shutil.rmtree(OUT)
    zips = {addon: pack(addon) for addon in IDS}
    for name, data in released.items():
        if not (OUT / name).exists():
            (OUT / name).write_bytes(data)
    entries = "\n".join(re.sub(r"<\?xml.*?\?>\s*", "", (SRC / a / "addon.xml").read_text(encoding="utf-8")).strip() for a in IDS)
    listing = OUT / "addons.xml"
    listing.write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<addons>\n{entries}\n</addons>\n', encoding="utf-8", newline="\n")
    ET.parse(listing)
    digest(listing)
    first = shutil.copy(zips["repository.hazza"], OUT)
    name = Path(first).name
    # Kodi's file manager reads the links on this page as files. It also remembers the list and treats
    # any file missing from it as not there, so the repository's index files must be listed too.
    # Without them, opening the repository after browsing here says "Could not connect to repository".
    links = "<br>\n".join(f'<a href="{n}">{n}</a>' for n in (name, "addons.xml", "addons.xml.sha256"))
    (OUT / "index.html").write_text(
        '<!DOCTYPE html>\n<html lang="en-GB">\n<head><meta charset="utf-8"><title>Hazza for Kodi</title></head>\n<body>\n'
        f'<h1>Hazza for Kodi</h1>\n<p>In Kodi, add this page\'s address as a source, then install this zip:</p>\n'
        f'{links}\n</body>\n</html>\n', encoding="utf-8", newline="\n")
    (OUT / ".nojekyll").touch()


if __name__ == "__main__":
    main()
