"""Runs once at login, then exits. Tells the skin what is in Favourites and what can be continued, picks the rows
for the next start, and installs two small files if they are missing or out of date:

- the player file that lets TMDb Helper send playback to Red Light
- the key map: holding OK opens Red Light's source list, and Esc works like Back on Home
"""
import sqlite3

import xbmc
import xbmcaddon
import xbmcvfs

import favourites
import progress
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


def main():
    if not xbmc.getCondVisibility("System.HasAddon(plugin.video.redlight)"):
        log("Red Light is not installed, so films and episodes can't play", xbmc.LOGWARNING)
    for name, task in (("favourites", lambda: favourites.publish(favourites.load())), ("progress", progress.publish),
                       ("rows", variety.roll)):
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


main()
