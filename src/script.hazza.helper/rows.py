"""Rows, kept ready on the device so they open at once.

A row is a TMDb Helper list. The first time, Hazza asks for the quick version (no logos, running times or trailers),
shows it and keeps it. warm() swaps kept rows for the full version while nobody is pressing anything, and prepares
the rows for the next start. Pictures are asked for in the size they are shown, not in the 4K that TMDb Helper gives.
"""
import json
import os
import re
import time
import zlib

import xbmc
import xbmcgui
import xbmcvfs

FOLDER = xbmcvfs.translatePath("special://profile/addon_data/script.hazza.helper/")
KEPT = FOLDER + "rows/"
PROGRESS = FOLDER + "progress.json"  # Continue Watching and Next Up, made by progress.py
ROW = "plugin://script.hazza.helper/row/?"
SOURCE = "plugin://plugin.video.themoviedb.helper/?"
DAY = 86400
KEEP = 10 * DAY  # older rows are fetched again before they are shown
SHORT = ("info=seasons", "info=episodes")  # these change when an episode airs, so they are only kept for half a day
FIELDS = ["title", "plot", "year", "rating", "runtime", "mpaa", "genre", "trailer", "uniqueid", "art", "season",
          "episode", "showtitle", "playcount"]
SIZES = {"poster": "w342", "fanart": "w1280", "card": "w780", "clearlogo": "w500", "thumb": "w500"}
KINDS = ("movie", "tvshow", "season", "episode")


def picture(url, use):
    """The same picture in the size that Hazza shows it."""
    if url.startswith("image://"):
        from urllib.parse import unquote  # slow to load, and saved rows do without
        url = unquote(url[8:].rstrip("/"))
    if "image.tmdb.org/t/p/" in url:
        return re.sub(r"/t/p/[^/]+/", "/t/p/%s/" % SIZES[use], url)
    if use not in ("fanart", "card"):  # fanart.tv's small version is 400 wide: enough for a poster or a logo
        return url.replace("//assets.fanart.tv/fanart/", "//assets.fanart.tv/bigpreview/")
    return url


def pictures(art):
    found = {name: picture(art[name], name) for name in ("poster", "clearlogo", "thumb") if art.get(name)}
    # TMDb has backdrops in every size, fanart.tv only in full
    wide = next((art[name] for name in ("backdrop", "fanart", "landscape") if "image.tmdb.org" in art.get(name, "")),
                art.get("fanart"))
    if wide:
        found.update(fanart=picture(wide, "fanart"), card=picture(wide, "card"))
    return found


def slim(item):
    """Only what Hazza shows, without the empty values."""
    ids, art = item.get("uniqueid", {}), dict(item.get("art", {}))
    kind = item["type"] if item.get("type") in KINDS else "tvshow"
    if kind not in ("season", "episode"):
        art.pop("thumb", None)
    found = {
        "kind": kind, "tmdb": str(ids.get("tmdb", "")), "show_tmdb": str(ids.get("tvshow.tmdb", "")),
        "path": item["file"], "title": item.get("title") or item["label"], "label": item["label"],
        "plot": item.get("plot"), "year": item.get("year"), "rating": round(item.get("rating") or 0, 1),
        "runtime": item.get("runtime"), "mpaa": item.get("mpaa"), "genre": item.get("genre"),
        "trailer": item.get("trailer"), "seasons": item.get("customproperties", {}).get("totalseasons"),
        "progress": item.get("customproperties", {}).get("watchedprogress"),
        "art": pictures(art), "played": item.get("playcount"), "show": item.get("showtitle")}
    found = {name: value for name, value in found.items() if value}
    if kind in ("season", "episode"):
        found.update(season=item.get("season", -1), episode=item.get("episode", -1))
    return found


def ask(directory, extra=(), end=None):
    """What another add-on lists, or None if it failed."""
    params = {"directory": directory, "media": "video", "properties": FIELDS + list(extra)}
    if end:
        params["limits"] = {"start": 0, "end": end}
    request = {"jsonrpc": "2.0", "id": 1, "method": "Files.GetDirectory", "params": params}
    result = json.loads(xbmc.executeJSONRPC(json.dumps(request))).get("result")
    return None if result is None else result.get("files") or []


def listing(directory, extra=(), end=None):
    return [slim(item) for item in ask(directory, extra, end) or []]


def fetch(query, full):
    extra = ("customproperties",) if full and "tmdb_type=tv" in query else ()  # has the number of seasons
    found = listing("%s%s&fanarttv=%s&nextpage=false&widget=true" % (SOURCE, query, "true" if full else "false"), extra,
                    1 if "info=details" in query else None)
    return [item for item in found if item.get("tmdb") or item["kind"] in ("season", "episode")]


def file_of(query):
    name = query.encode("utf-8")
    return "%s%08x%08x.json" % (KEPT, zlib.crc32(name), zlib.crc32(name[::-1]))


def read(query):
    """(items, are they the full version, age in seconds), or None."""
    try:
        path = file_of(query)
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        return saved["items"], saved["full"], time.time() - os.path.getmtime(path)
    except (OSError, ValueError, KeyError):
        return None


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        return saved if isinstance(saved, dict) else {}
    except (OSError, ValueError):
        return {}


def read_progress():
    saved = read_json(PROGRESS)
    return saved if isinstance(saved.get("lists"), dict) else {}


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    part = "%s.%d" % (path, time.time_ns())
    with open(part, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(part, path)


def keep(query, items, full):
    write(file_of(query), {"query": query, "full": full, "items": items})


def load(query):
    """One page of a row."""
    saved, short = read(query), query.startswith(SHORT)
    if saved and saved[2] < (DAY // 2 if short else KEEP):
        return saved[0]
    full = "info=details" in query
    items = fetch(query, full)
    if items:
        keep(query, items, full)
        return items
    return saved[0] if saved else []


def pages(query, length):
    """The row's page and the ones after it, without titles that TMDb gives twice."""
    if length < 2:
        return load(query)
    first = re.search(r"&page=(\d+)", query)
    start, query = int(first.group(1)) if first else 1, re.sub(r"&page=\d*", "", query)
    seen = {}
    for number in range(start, start + length):
        for item in load("%s&page=%d" % (query, number) if number > 1 or first else query):
            seen.setdefault((item["kind"], item.get("tmdb") or item["path"]), item)
    return list(seen.values())


def is_basic(item):
    """True for the quick version, which lacks what the title page shows."""
    return item["kind"] in ("movie", "tvshow") and not any(item.get(name) for name in ("mpaa", "trailer", "runtime", "seasons"))


def list_item(item):
    get = item.get
    li = xbmcgui.ListItem(get("label") or item["title"], path=item["path"], offscreen=True)
    li.setArt(get("art", {}))
    if get("seasons"):
        li.setProperty("TotalSeasons", str(item["seasons"]))
    if get("progress"):
        li.setProperty("WatchedProgress", str(item["progress"]))
    if get("continuing"):
        li.setProperty("HazzaContinuing", "1")  # its title page offers to take it off Continue Watching
    if is_basic(item):
        li.setProperty("HazzaBasic", "1")  # the title page looks up the rest
    tag = li.getVideoInfoTag()
    tag.setMediaType(item["kind"])
    tag.setTitle(item["title"])
    tag.setPlot(get("plot", ""))
    tag.setYear(get("year", 0))
    tag.setRating(get("rating", 0.0))
    tag.setDuration(get("runtime", 0))
    tag.setMpaa(get("mpaa", ""))
    tag.setGenres(get("genre", []))
    tag.setTrailer(get("trailer", ""))
    ids = {"tmdb": get("tmdb", ""), "tvshow.tmdb": get("show_tmdb", "")}
    tag.setUniqueIDs({name: value for name, value in ids.items() if value}, "tmdb")
    if "season" in item:
        tag.setSeason(item["season"])
        if item["kind"] == "episode":
            tag.setEpisode(item["episode"])
        tag.setTvShowTitle(get("show", ""))
        if get("played"):
            tag.setPlaycount(item["played"])
    return item["path"], li, item["kind"] in ("tvshow", "season")


def tidy():
    """Forgets rows that are too old to show. Returns the ones that only have the quick version, newest first."""
    basic = []
    if os.path.exists(FOLDER + "based_on_faves.json"):  # Hazza 0.4 kept that row here
        os.remove(FOLDER + "based_on_faves.json")
    try:
        for entry in list(os.scandir(KEPT)):
            changed = entry.stat().st_mtime
            if time.time() - changed > KEEP or not entry.name.endswith(".json"):
                os.remove(entry.path)
                continue
            with open(entry.path, encoding="utf-8") as f:
                head = f.read(600)
            found = re.match(r'\{"query":"([^"]+)","full":false', head)
            if found and not found.group(1).startswith(SHORT):
                basic.append((changed, found.group(1)))
    except OSError:
        pass
    return [query for _, query in sorted(basic, reverse=True)]


def every_card():
    """The cards of all kept rows."""
    for name in os.listdir(KEPT) if os.path.exists(KEPT) else ():
        yield from read_json(KEPT + name).get("items", [])


def warm(queries, monitor):
    """Gets rows and their first pictures ready, one at a time, while nobody is pressing anything. It ends when all is
    ready, when a video starts, or after waiting for ten minutes altogether; the next start carries on from there.
    queries: {TMDb Helper's parameters: the pictures its cards show}"""
    from urllib.parse import quote
    patience = 600

    def quiet(seconds):
        nonlocal patience
        while xbmc.getGlobalIdleTime() < seconds:
            patience -= 4
            if patience < 0 or monitor.waitForAbort(4):
                return False
        return not (xbmc.Player().isPlayingVideo() or monitor.waitForAbort(0.3))

    done = 0
    for query, names in queries.items():
        saved = read(query)
        # Popular lists change daily; the rest hardly do
        if not saved or not saved[1] or saved[2] > (DAY if "trending" in query else 5 * DAY):
            if not quiet(8):
                return done
            items = fetch(query, True)
            if items:
                keep(query, items, True)
                done += 1
                for url in [item["art"][name] for item in items[:8] for name in names if name in item.get("art", {})]:
                    if not quiet(3):
                        return done
                    xbmcvfs.File("image://%s/" % quote(url, safe="")).close()  # opening a picture keeps it
    return done
