"""plugin://script.hazza.helper/?info=based_on_faves[&length=<how many lots of 20>]

Mixes TMDb Helper's recommendations for a few of your favourites into one row. The result is kept for the day,
or until the favourites change, so the row normally opens at once.
"""
import json
import random
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import zip_longest
from urllib.parse import parse_qs, unquote

import xbmc
import xbmcgui
import xbmcplugin
import xbmcvfs

import favourites

FOLDER = "special://profile/addon_data/script.hazza.helper/"
CACHE = FOLDER + "based_on_faves.json"
SEEDS, PAGE = 4, 20
SOURCE = ("plugin://plugin.video.themoviedb.helper/?info=recommendations&tmdb_type=%s&tmdb_id=%s"
          "&fanarttv=true&nextpage=false&widget=true")
FIELDS = ["title", "plot", "year", "rating", "runtime", "mpaa", "genre", "trailer", "uniqueid", "art", "customproperties"]
ART = ("poster", "fanart", "clearlogo", "landscape")


def recommended(seed):
    kind, tmdb_id, _ = seed
    request = {"jsonrpc": "2.0", "id": 1, "method": "Files.GetDirectory", "params": {
        "directory": SOURCE % ("movie" if kind == "movie" else "tv", tmdb_id), "media": "video", "properties": FIELDS}}
    found = json.loads(xbmc.executeJSONRPC(json.dumps(request))).get("result", {}).get("files", [])
    return [slim(item) for item in found if item.get("uniqueid", {}).get("tmdb")]


def slim(item):
    art = item.get("art", {})
    return {
        "kind": "movie" if item.get("type") == "movie" else "tvshow", "tmdb": item["uniqueid"]["tmdb"],
        "path": item["file"], "title": item.get("title") or item["label"], "plot": item.get("plot", ""),
        "year": item.get("year", 0), "rating": item.get("rating", 0), "runtime": item.get("runtime", 0),
        "mpaa": item.get("mpaa", ""), "genre": item.get("genre", []), "trailer": item.get("trailer", ""),
        "seasons": item.get("customproperties", {}).get("totalseasons", ""),
        "art": {name: unquote(art[name][8:-1]) if art[name].startswith("image://") else art[name]
                for name in ART if art.get(name)}}


def mix(lists, owned):
    """One title from each favourite in turn, with titles that several favourites share first."""
    shared = {}
    for item in (i for group in zip_longest(*lists) for i in group if i):
        key = "%s:%s" % (item["kind"], item["tmdb"])
        if key not in owned:
            shared.setdefault(key, [item, 0])[1] += 1
    return [item for item, _ in sorted(shared.values(), key=lambda pair: -pair[1])]


def based_on_faves():
    rows = favourites.load()
    favourites.publish(rows)
    if not rows:
        return []
    owned = ["%s:%s" % row[:2] for row in rows]
    key = time.strftime("all %Y-%m-%d ") + ",".join(owned)
    if xbmcvfs.exists(CACHE):
        with xbmcvfs.File(CACHE) as f:
            try:
                saved = json.loads(f.read())
                if saved["key"] == key:
                    return saved["items"]
            except (ValueError, KeyError):
                pass
    # The newest favourite always counts; the others are drawn afresh each day
    seeds = rows[:1] + random.Random(key).sample(rows[1:], min(SEEDS - 1, len(rows) - 1))
    with ThreadPoolExecutor(2) as pool:
        items = mix(list(pool.map(recommended, seeds)), set(owned))
    if items:
        xbmcvfs.mkdirs(FOLDER)
        with xbmcvfs.File(CACHE, "w") as f:
            f.write(json.dumps({"key": key, "items": items}))
    return items


def list_item(item):
    li = xbmcgui.ListItem(item["title"], path=item["path"])
    li.setArt(item["art"])
    li.setProperty("TotalSeasons", str(item["seasons"]))
    tag = li.getVideoInfoTag()
    tag.setMediaType(item["kind"])
    tag.setTitle(item["title"])
    tag.setPlot(item["plot"])
    tag.setYear(item["year"])
    tag.setRating(item["rating"])
    tag.setDuration(item["runtime"])
    tag.setMpaa(item["mpaa"])
    tag.setGenres(item["genre"])
    tag.setTrailer(item["trailer"])
    tag.setUniqueIDs({"tmdb": str(item["tmdb"])}, "tmdb")
    return item["path"], li, item["kind"] == "tvshow"


def main():
    handle, items = int(sys.argv[1]), []
    if "info=based_on_faves" in sys.argv[2]:
        try:
            length = parse_qs(sys.argv[2].lstrip("?")).get("length", ["1"])[0]
            items = based_on_faves()[:PAGE * (int(length) if length.isdigit() else 1)]
        except sqlite3.Error as error:
            xbmc.log("[Hazza] favourites: %s" % error, xbmc.LOGWARNING)
        xbmcplugin.addDirectoryItems(handle, [list_item(item) for item in items])
    else:
        row = xbmcgui.ListItem("Based on your Faves")
        xbmcplugin.addDirectoryItem(handle, "plugin://script.hazza.helper/?info=based_on_faves", row, True)
    xbmcplugin.setContent(handle, "videos")
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)


main()
