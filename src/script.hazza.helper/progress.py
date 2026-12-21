"""Tells the skin whether Red Light has anything to continue, so its rows know when to show Trending instead."""
import json
import sqlite3
from contextlib import closing

import xbmc
import xbmcvfs

FOLDER = "special://profile/addon_data/plugin.video.redlight/databases/"
# Red Light keeps a separate history for each tracking service; 0 is its own, which needs no account
HISTORY = {"0": "watched.db", "1": "traktcache.db", "2": "simklcache.db", "3": "mdblistcache.db",
           "4": "punchplaycache.db", "5": "wetrakrcache.db"}
LISTS = {"Hazza.Continue": "build_continue_watching", "Hazza.Films": "build_movie_list&action=in_progress_movies",
         "Hazza.NextUp": "build_next_episode"}


def connect(name):
    path = xbmcvfs.translatePath(FOLDER + name)
    if not xbmcvfs.exists(path):
        raise sqlite3.OperationalError("Red Light has no %s yet" % name)
    return closing(sqlite3.connect(path, timeout=10))


def history():
    """[(kind, tmdb id, title)] of what was watched or started, newest first, each title once."""
    with connect("settings.db") as db:
        found = db.execute("SELECT setting_value FROM settings WHERE setting_id='watched_indicators'").fetchone()
    with connect(HISTORY.get(str(found[0]) if found else "0", "watched.db")) as db:
        rows = db.execute("SELECT db_type, media_id, title, last_played FROM watched UNION ALL "
                          "SELECT db_type, media_id, title, last_played FROM progress ORDER BY last_played DESC").fetchall()
    seen = {}
    for kind, tmdb_id, title, _ in rows:
        seen.setdefault(("movie" if kind == "movie" else "tvshow", str(tmdb_id)), title or "")
    return [(*key, title) for key, title in seen.items()]


def has_items(mode):
    request = {"jsonrpc": "2.0", "id": 1, "method": "Files.GetDirectory", "params": {
        "directory": "plugin://plugin.video.redlight/?mode=" + mode, "media": "video", "limits": {"end": 1}}}
    return bool(json.loads(xbmc.executeJSONRPC(json.dumps(request))).get("result", {}).get("files"))


def publish():
    if xbmc.getSkinDir() != "skin.hazza":
        return
    started = bool(history())  # when nothing was ever watched, there is no need to ask Red Light
    for name, mode in LISTS.items():
        wanted = "1" if started and has_items(mode) else ""
        if xbmc.getInfoLabel("Skin.String(%s)" % name) != wanted:
            xbmc.executebuiltin("Skin.SetString(%s,%s)" % (name, wanted) if wanted else "Skin.Reset(%s)" % name)
