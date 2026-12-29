"""Runs once at login, then exits. It first leaves Kodi alone for a while: other add-ons start at the same time, and on a
Fire TV that is enough to hold up Home. Then it tells the skin what is in Favourites and what can be continued, picks the rows
for the next start, gets this visit's and the next one's rows ready while nobody is pressing anything (see rows.py),
and installs two small files if they are missing or out of date:

- the player file that lets TMDb Helper send playback to Red Light
- the key map: holding OK opens Red Light's source list, and Esc works like Back on Home
"""
import xbmc

if xbmc.Monitor().waitForAbort(15):
    raise SystemExit

import sqlite3
from itertools import chain

import xbmcaddon
import xbmcvfs

import faves
import favourites
import progress
import rows
import search
import variety

RESOURCES = xbmcaddon.Addon().getAddonInfo("path") + "/resources/"
FILES = (
    ("players/hazza_redlight.json", "special://profile/addon_data/plugin.video.themoviedb.helper/players/"),
    ("keymaps/hazza.xml", "special://profile/keymaps/"),
)


def log(text, level=xbmc.LOGINFO):
    xbmc.log("[Hazza] " + text, level)


def read(path):
    if not xbmcvfs.exists(path):
        return ""
    with xbmcvfs.File(path) as f:
        return f.read()


def install(source, folder):
    """Returns True if the file had to be written."""
    wanted, target = read(RESOURCES + source), folder + source.split("/")[-1]
    if not wanted:
        raise OSError("missing from the add-on: " + source)
    if read(target) == wanted:
        return False
    xbmcvfs.mkdirs(folder)
    with xbmcvfs.File(target, "w") as f:
        if not f.write(wanted):
            raise OSError("could not write " + target)
    return True


def bring_progress_up_to_date():
    """Asks Red Light what there is to continue, at a moment when nobody is pressing anything if there is one soon."""
    monitor = xbmc.Monitor()
    for _ in range(20):
        if xbmc.getGlobalIdleTime() >= 5:
            break
        if monitor.waitForAbort(3):
            return
    progress.refresh()


def prepare(now, later):
    """Everything that the tabs are likely to show, the open ones first."""
    search.learn(chain(favourites.cards().values(), rows.every_card()))
    wanted = variety.lists(now)
    try:
        owned = favourites.load()
        wanted.update({query: ("poster",) for query in faves.seeds(owned)})
        for kind in favourites.KINDS:
            favourites.row(kind)  # makes the cards that are missing
        for item in favourites.cards().values():  # favourites whose card was made from the quick version
            if rows.is_basic(item):
                full = rows.load("info=details&tmdb_type=%s&tmdb_id=%s"
                                 % ("movie" if item["kind"] == "movie" else "tv", item["tmdb"]))
                if full and not rows.is_basic(full[0]):
                    favourites.remember(full[0])
    except sqlite3.Error as error:
        log("favourites: %s" % error)
    basic = rows.tidy()[:20]
    for query, names in chain(variety.lists(later).items() if later else (), ((query, ("poster",)) for query in basic)):
        wanted.setdefault(query, names)
    ready = rows.warm(wanted, xbmc.Monitor())
    log("%d rows made ready" % ready)
    if ready and not xbmc.Player().isPlayingVideo() and not xbmc.Monitor().abortRequested():
        search.learn(chain(favourites.cards().values(), rows.every_card()))


def main():
    now, later = variety.current(), {}

    def roll():
        later.update(variety.roll())

    if not xbmc.getCondVisibility("System.HasAddon(plugin.video.redlight)"):
        log("Red Light is not installed, so films and episodes can't play", xbmc.LOGWARNING)
    for name, task in (("favourites", lambda: favourites.publish(favourites.load())), ("rows", roll)):
        try:
            task()
        except sqlite3.Error as error:
            log("%s: %s" % (name, error))
    for source, folder in FILES:
        try:
            changed = install(source, folder)
        except OSError as error:
            log("install failed: %s" % error, xbmc.LOGERROR)
            continue
        log("%s %s" % (source, "installed" if changed else "is up to date"))
        if changed and source.startswith("keymaps/"):
            xbmc.executebuiltin("Action(reloadkeymaps)")
    if xbmc.getSkinDir() == "skin.hazza":
        try:
            bring_progress_up_to_date()
        except sqlite3.Error as error:
            log("progress: %s" % error)
        prepare(now, later)


main()
