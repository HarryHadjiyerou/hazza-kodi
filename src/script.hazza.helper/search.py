"""Search results while you type.

First come the matching titles that are on the device already, which is nearly at once. When no more letters come in, TMDb
Helper is asked for the rest, films and TV together and one search at a time. That takes a few seconds.
"""
import json
import os
import re
import time
import unicodedata
from threading import Thread
from urllib.parse import quote

import xbmc
import xbmcgui

import rows

KEPT = rows.FOLDER + "search.json"  # the last few searches, so that deleting a letter is instant
LAST = 12
TITLES = rows.FOLDER + "titles.txt"  # made by learn()
QUERY, BUSY, FULL = "Hazza.Query", "Hazza.Searching", "Hazza.Full"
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


def plain(text):
    """Letters and numbers only, so that amelie finds Amélie and spider man finds Spider-Man."""
    text = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    return " ".join(word for word in re.sub(r"[^\w]+", " ", text.replace("'", "").replace("’", "")).split() if word != "and")


def learn(items):
    """Keeps every title that is already on the device in one file: how it is spelt, on how many rows it is, its card."""
    known = {}
    for item in items:
        if item["kind"] in ("movie", "tvshow") and item.get("tmdb") and item.get("art", {}).get("poster"):
            key = (item["kind"], item["tmdb"])
            times, best = known.get(key, (0, item))
            known[key] = (times + 1, item if rows.is_basic(best) else best)
    lines = ["%s\t%d\t%s\n" % (plain(item["title"]), times, json.dumps(item, separators=(",", ":")))
             for times, item in known.values()]
    part = TITLES + ".part"
    with open(part, "w", encoding="utf-8") as f:
        f.writelines(lines)
    os.replace(part, TITLES)


def on_device(text):
    """The titles on the device that have a word starting with what was typed. Takes no time and asks nobody."""
    wanted, found = plain(text), {"movie": [], "tvshow": []}
    if not wanted:
        return found
    joined, matches = wanted.replace(" ", ""), []
    try:
        with open(TITLES, encoding="utf-8") as f:
            for line in f:
                title, times, card = line.split("\t", 2)
                if title == wanted:
                    rank = 0
                elif title.startswith(wanted) or title.startswith("the " + wanted):
                    rank = 1
                elif " " + wanted in title or (len(joined) > 3 and title.replace(" ", "").startswith(joined)):
                    rank = 2
                else:
                    continue
                matches.append((rank, -int(times), len(matches), card))
    except (OSError, ValueError):
        return found
    for _, _, _, card in sorted(matches):
        item = json.loads(card)
        if len(found[item["kind"]]) < 20:
            found[item["kind"]].append(item)
    return found


def results(kind, query):
    """What can be shown at once: an earlier search, or else the titles on the device."""
    text = " ".join(query.lower().split())
    return (read().get(text) or on_device(text))[kind] if text else []


def wanted_still(query, seconds):
    """Waits, and says whether nothing else was typed meanwhile."""
    home, monitor = xbmcgui.Window(10000), xbmc.Monitor()
    for _ in range(int(seconds * 10)):
        if home.getProperty(QUERY) != query or monitor.waitForAbort(0.1):
            return False
    return home.getProperty(QUERY) == query


def carry_on(kind, query):
    """After a row was filled. The films row's script then looks up the rest, for both rows."""
    home, text = xbmcgui.Window(10000), " ".join(query.lower().split())
    if home.getProperty(QUERY) == query:
        home.setProperty("Hazza.Found." + kind, query)
    if kind != "movie":
        return
    home.clearProperty("Hazza.Looking")  # the skin may pass on the next letter
    if home.getProperty(FULL) == query:
        return
    if text not in read():
        if not wanted_still(query, 0.8 if len(text) > 2 else 1.8):
            return
        for _ in range(100):  # one search at a time: wait for the one before, for at most 15 seconds
            if time.time() - float(home.getProperty(BUSY) or 0) > 30:
                break
            if not wanted_still(query, 0.2):
                return
        home.setProperty(BUSY, str(time.time()))
        try:
            found = look_up(text)
        finally:
            home.clearProperty(BUSY)
        if found:
            # What is on the screen already stays where it is, and the rest comes after it
            merged = {}
            for name, first in on_device(text).items():
                shown = {item["tmdb"] for item in first}
                merged[name] = first + [item for item in found[name] if item.get("tmdb") not in shown]
            saved = dict(list(read().items())[1 - LAST:])
            saved[text] = merged
            rows.write(KEPT, saved)
    if home.getProperty(QUERY) == query:
        home.setProperty(FULL, query)  # part of the rows' paths, so both load again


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
