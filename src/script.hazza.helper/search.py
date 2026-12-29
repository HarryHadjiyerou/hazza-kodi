"""Search results while you type.

The films row asks for films and TV together, one search at a time; the TV row then shows what was found with it.
A search that is no longer wanted, because more letters came in, stops before it asks anything.
"""
import json
import time
from threading import Thread
from urllib.parse import quote

import xbmc
import xbmcgui

import rows

KEPT = rows.FOLDER + "search.json"  # the last few searches, so that deleting a letter is instant
LAST = 12
QUERY, BUSY = "Hazza.Query", "Hazza.Searching"
KEYS = 24  # letters that the skin's own keyboard can hold


def read():
    try:
        with open(KEPT, encoding="utf-8") as f:
            found = json.load(f)
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def best_first(items, text):
    """TMDb puts obscure titles first while a word is only half typed, so go by how many people have voted."""
    def rank(item):
        title = (item.get("title") or item["label"]).lower()
        votes = int(str(item.get("votes") or 0).replace(",", "") or 0)
        return (title == text and votes > 50, votes)
    return sorted((item for item in items if item.get("art", {}).get("poster")), key=rank, reverse=True)


def look_up(text):
    """{"movie": cards, "tvshow": cards}, or None if TMDb Helper could not say."""
    found = {}

    def one(kind, name):
        items = rows.ask("%sinfo=search&tmdb_type=%s&query=%s&fanarttv=false&nextpage=false&widget=true"
                         % (rows.SOURCE, name, quote(text)), ("votes",))
        if items is not None:
            found[kind] = [rows.slim(item) for item in best_first(items, text)]

    threads = [Thread(target=one, args=pair) for pair in (("movie", "movie"), ("tvshow", "tv"))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return found if len(found) == 2 else None


def results(kind, query):
    text, home = " ".join(query.lower().split()), xbmcgui.Window(10000)
    if not text:
        return []
    saved = read()
    if text not in saved:
        for _ in range(100):  # until the search before this one is done, for at most 15 seconds
            if home.getProperty(QUERY) != query:
                return []
            if time.time() - float(home.getProperty(BUSY) or 0) > 30:
                break
            xbmc.sleep(150)
        home.setProperty(BUSY, str(time.time()))
        try:
            found = look_up(text)
        finally:
            home.clearProperty(BUSY)
        if found is None:
            return []
        saved = dict(list(read().items())[1 - LAST:])
        saved[text] = found
        rows.write(KEPT, saved)
    return saved[text][kind]


def done(kind, query):
    """The skin waits for this before it shows the row, and before it asks for the other one."""
    home = xbmcgui.Window(10000)
    if home.getProperty(QUERY) == query:
        home.setProperty("Hazza.Found." + kind, query)


def type_it():
    """Kodi's full keyboard, for accents, signs and dictation. What is typed goes into the skin's own keyboard."""
    home = xbmcgui.Window(10000)
    text = xbmcgui.Dialog().input("Search films and TV", home.getProperty("Hazza.Typed")).strip()
    if not text:
        return
    for number in range(1, KEYS + 1):
        name, letter = "Hazza.Key.%d" % number, text[number - 1:number]
        home.setProperty(name, letter) if letter else home.clearProperty(name)
    home.setProperty("Hazza.Typed", text)
    home.setProperty(QUERY, text)
