"""Red Light's favourites, as Hazza uses them. Shared by the service, the button and the rows on the Favourites tab."""
import json
import os
import sqlite3
import zlib
from contextlib import closing

import xbmcgui
import xbmcvfs

import rows as store

CARDS = store.FOLDER + "favourites.json"  # what the cards show, so the tab opens without asking anyone
RED_LIGHT = "plugin://plugin.video.redlight/?"
LISTS = {"movie": "mode=build_movie_list&action=favorites_movies", "tvshow": "mode=build_tvshow_list&action=favorites_tvshows"}
DATABASE = "special://profile/addon_data/plugin.video.redlight/databases/favourites.db"
KINDS = ("movie", "tvshow")


def connect():
    path = xbmcvfs.translatePath(DATABASE)
    if not xbmcvfs.exists(path):
        raise sqlite3.OperationalError("Red Light has no favourites database yet")
    return closing(sqlite3.connect(path, timeout=10))


def load():
    """[(kind, tmdb id, title)], newest first."""
    with connect() as db:
        rows = db.execute("SELECT db_type, tmdb_id, title FROM favourites ORDER BY rowid DESC").fetchall()
    return [(kind, str(tmdb_id), title) for kind, tmdb_id, title in rows if kind in KINDS]


def publish(rows):
    """Tells the skin what is on the list, e.g. ;movie:603;tvshow:1396; The key is part of the rows' paths, so
    they load again when, and only when, the list changes."""
    text = ";%s;" % ";".join("%s:%s" % row[:2] for row in rows) if rows else ""
    window = xbmcgui.Window(10000)
    window.setProperty("Hazza.Fav", text)
    window.setProperty("Hazza.FavKey", "%08x" % zlib.crc32(text.encode("utf-8")))


def cards():
    try:
        with open(CARDS, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def remember(item):
    """Keeps a card for a title that is being added."""
    store.write(CARDS, {**cards(), "%s:%s" % (item["kind"], item["tmdb"]): item})


def row(kind):
    """The favourites of one kind as cards, newest first. Every favourite is there, even if only by name."""
    rows, known = [found for found in load() if found[0] == kind], cards()
    if any("%s:%s" % found[:2] not in known for found in rows):
        # Added in Red Light, or before Hazza kept cards
        fresh = {"%s:%s" % (item["kind"], item["tmdb"]): item for item in store.listing(RED_LIGHT + LISTS[kind]) if item.get("tmdb")}
        known = {**fresh, **cards()}
        owned = {"%s:%s" % found[:2] for found in load()}
        store.write(CARDS, {name: item for name, item in known.items() if name in owned})
    return [known.get("%s:%s" % (_, tmdb_id)) or {
        "kind": kind, "tmdb": tmdb_id, "title": title, "label": title,
        "path": "plugin://plugin.video.themoviedb.helper/?info=details&tmdb_type=%s&tmdb_id=%s"
                % ("movie" if kind == "movie" else "tv", tmdb_id)} for _, tmdb_id, title in rows]


def add(kind, tmdb_id, title):
    with connect() as db, db:
        db.execute("INSERT OR IGNORE INTO favourites (db_type, tmdb_id, title) VALUES (?, ?, ?)", (kind, tmdb_id, title))


def remove(kind, tmdb_id):
    with connect() as db, db:
        db.execute("DELETE FROM favourites WHERE db_type=? AND tmdb_id=?", (kind, tmdb_id))
