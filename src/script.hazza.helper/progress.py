"""Continue Watching and Next Up, kept ready on the device.

Red Light makes these lists. It can take many seconds on a Fire TV, and Kodi crashes when Red Light is asked for
several at once. So the skin never asks: it shows the copy kept here, and refresh() renews that copy one list at a time,
some while after Kodi has started and after a video has stopped.
"""
import json
import re
import sqlite3
import time
import zlib
from contextlib import closing

import xbmc
import xbmcgui
import xbmcvfs

import rows

FOLDER = "special://profile/addon_data/plugin.video.redlight/databases/"
RED_LIGHT = "plugin://plugin.video.redlight/?mode="
# Red Light keeps a separate history for each tracking service; 0 is its own, which needs no account
HISTORY = {"0": "watched.db", "1": "traktcache.db", "2": "simklcache.db", "3": "mdblistcache.db",
           "4": "punchplaycache.db", "5": "wetrakrcache.db"}
LISTS = {"continue": "build_continue_watching", "films": "build_movie_list&action=in_progress_movies",
         "nextup": "build_next_episode"}
LONGEST = 40
REMOVED = rows.FOLDER + "removed.json"  # {title: when it was last watched before you took it off Continue Watching}
STALE = 12 * 3600  # new episodes come out without anything being watched
BUSY, WANTED = "Hazza.AskingRedLight", "Hazza.PlayWanted"


def connect(name):
    path = xbmcvfs.translatePath(FOLDER + name)
    if not xbmcvfs.exists(path):
        raise sqlite3.OperationalError("Red Light has no %s yet" % name)
    return closing(sqlite3.connect(path, timeout=10))


def database():
    with connect("settings.db") as db:
        found = db.execute("SELECT setting_value FROM settings WHERE setting_id='watched_indicators'").fetchone()
    return HISTORY.get(str(found[0]) if found else "0", "watched.db")


def played():
    """{(kind, tmdb id): (title, when)} of what was watched or started, newest first."""
    with connect(database()) as db:
        found = db.execute("SELECT db_type, media_id, title, last_played FROM watched UNION ALL "
                           "SELECT db_type, media_id, title, last_played FROM progress ORDER BY last_played DESC").fetchall()
    seen = {}
    for kind, tmdb_id, title, when in found:
        seen.setdefault(("movie" if kind == "movie" else "tvshow", str(tmdb_id)), (title or "", str(when or "")))
    return seen


def history():
    """[(kind, tmdb id, title)] of what was watched or started, newest first, each title once."""
    return [(*key, title) for key, (title, _) in played().items()]


def name_of(item):
    """movie:603 for a film, tvshow:1396 for any episode of a series."""
    if item["kind"] == "movie":
        return "movie:" + item.get("tmdb", "")
    link = re.search(r"[?&]tmdb_id=(\d+)", item["path"])
    return "tvshow:" + (item.get("show_tmdb") or (link.group(1) if link else ""))


def without_removed(lists):
    """Leaves out what was taken off, unless it has been watched since."""
    removed = rows.read_json(REMOVED)
    if removed:
        when = {"%s:%s" % key: value[1] for key, value in played().items()}
        removed = {name: then for name, then in removed.items() if when.get(name, "") <= then}
        rows.write(REMOVED, removed)
    return {name: [item for item in items if name_of(item) not in removed] for name, items in lists.items()}


def remove(kind, tmdb_id):
    """Takes a title off Continue Watching. Red Light keeps its history and your place in it."""
    name = "%s:%s" % (kind, tmdb_id)
    rows.write(REMOVED, {**rows.read_json(REMOVED), name: played().get((kind, tmdb_id), ("", ""))[1]})
    saved = rows.read_progress()
    saved["lists"] = without_removed(saved.get("lists", {}))
    rows.write(rows.PROGRESS, saved)
    publish(saved["lists"])


def mark():
    """(something that changes whenever the history does, is there any history)"""
    name = database()
    with connect(name) as db:
        watched = db.execute("SELECT count(*), max(last_played) FROM watched").fetchone()
        started = db.execute("SELECT count(*), max(last_played), total(resume_point) FROM progress").fetchone()
    return "%s %s %s" % (name, watched, started), bool(watched[0] or started[0])


def publish(lists):
    """Tells the skin which lists there are. A changed key makes its row load again, an empty one shows Trending."""
    for name in LISTS:
        items = lists.get(name)
        key = "%08x" % zlib.crc32(json.dumps(items, sort_keys=True).encode()) if items else ""
        setting = "Hazza.Kept." + name
        if xbmc.getInfoLabel("Skin.String(%s)" % setting) != key:
            xbmc.executebuiltin("Skin.SetString(%s,%s)" % (setting, key) if key else "Skin.Reset(%s)" % setting)


def refresh():
    """Renews the kept lists if the history changed or they are old. Returns True if there was something to renew."""
    home, now = xbmcgui.Window(10000), time.time()
    if xbmc.getSkinDir() != "skin.hazza" or now - float(home.getProperty(BUSY) or 0) < 180:
        return False
    current, any_history = mark()
    saved = rows.read_progress()
    lists = saved.get("lists", {})
    if saved.get("mark") == current and 0 <= now - saved.get("time", 0) < STALE:
        publish(lists)
        return False
    fresh = {}
    try:
        for name, mode in LISTS.items():
            if home.getProperty(WANTED) or xbmc.Player().isPlayingVideo():
                break  # playing comes first; what is missing is renewed next time
            home.setProperty(BUSY, str(time.time()))
            found = rows.ask(RED_LIGHT + mode, ("customproperties",), LONGEST) if any_history else []
            if found is None:
                break
            fresh[name] = [rows.slim(item) for item in found]
    finally:
        home.clearProperty(BUSY)
    whole = len(fresh) == len(LISTS)
    lists.update(fresh)
    lists = without_removed(lists)
    rows.write(rows.PROGRESS, {"mark": current if whole else "", "time": now, "lists": lists})
    publish(lists)
    xbmc.log("[Hazza] progress: %s in %.1f s" % (", ".join("%s %d" % (n, len(i)) for n, i in fresh.items()) or "nothing",
                                                 time.time() - now), xbmc.LOGINFO)
    return True


def after_playing():
    """Red Light saves your place shortly after a video stops, so look a few times, then give up."""
    monitor = xbmc.Monitor()
    for _ in range(4):
        if xbmc.Player().isPlayingVideo() or refresh() or monitor.waitForAbort(3):
            return


def make_way():
    """Before playing: lets a list that Red Light is making finish, for at most ten seconds."""
    home = xbmcgui.Window(10000)
    if home.getProperty(BUSY):
        home.setProperty(WANTED, "1")
        for _ in range(50):
            if not home.getProperty(BUSY):
                break
            xbmc.sleep(200)
        home.clearProperty(WANTED)
