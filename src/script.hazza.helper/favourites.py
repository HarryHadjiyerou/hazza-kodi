"""Red Light's favourites, as Hazza uses them. Shared by the service, the button and the "Based on your Faves" row."""
import sqlite3
from contextlib import closing

import xbmcgui
import xbmcvfs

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
    """Tells the skin what is on the list, e.g. ;movie:603;tvshow:1396;"""
    text = ";%s;" % ";".join("%s:%s" % row[:2] for row in rows) if rows else ""
    xbmcgui.Window(10000).setProperty("Hazza.Fav", text)


def add(kind, tmdb_id, title):
    with connect() as db, db:
        db.execute("INSERT OR IGNORE INTO favourites (db_type, tmdb_id, title) VALUES (?, ?, ?)", (kind, tmdb_id, title))


def remove(kind, tmdb_id):
    with connect() as db, db:
        db.execute("DELETE FROM favourites WHERE db_type=? AND tmdb_id=?", (kind, tmdb_id))
