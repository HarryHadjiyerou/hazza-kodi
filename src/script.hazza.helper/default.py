"""Run-once actions for the Hazza skin. Nothing here keeps running.

RunScript(script.hazza.helper,open_title,<list id>)  opens the title page for a "More like this" card
RunScript(script.hazza.helper,play[,<list id>])      plays the film or episode straight away
RunScript(script.hazza.helper,sources)               opens Red Light's source list, which has no size limit
RunScript(script.hazza.helper,hold)                  long press on OK: the same, for whatever is focused
RunScript(script.hazza.helper,favourite)             adds the open title to Red Light's favourites, or removes it
RunScript(script.hazza.helper,remove)                takes the open title off Continue Watching
RunScript(script.hazza.helper,progress)              brings Continue Watching up to date after a video
RunScript(script.hazza.helper,type)                  opens Kodi's keyboard for the Search tab
RunScript(script.hazza.helper,reroll)                puts new rows on Home now

Without a list id the film or episode is the one the open title page is about.
"""
import sqlite3
import sys
from urllib.parse import parse_qs, urlencode, urlsplit

import xbmc
import xbmcgui

import favourites
import progress
import rows
import variety

ART = ("poster", "fanart", "card", "clearlogo", "landscape", "thumb")
RED_LIGHT = "plugin.video.redlight"
TITLE_PLAY = "5010"
TITLE_LISTS = ("5802", "5901")


def reader(list_id=""):
    prefix = "Container(%s).ListItem" % list_id if list_id else "ListItem"
    return lambda name: xbmc.getInfoLabel("%s.%s" % (prefix, name))


def number(text, kind):
    try:
        return kind(text.replace(",", ""))
    except ValueError:
        return kind(0)


def open_title(list_id):
    info = reader(list_id)
    item = xbmcgui.ListItem(info("Label"), path=info("FileNameAndPath"))
    item.setArt({name: info("Art(%s)" % name) for name in ART if info("Art(%s)" % name)})
    for name in ("TotalSeasons", "HazzaBasic"):
        item.setProperty(name, info("Property(%s)" % name))
    tag = item.getVideoInfoTag()
    tag.setMediaType(info("DBType"))
    tag.setTitle(info("Title") or info("Label"))
    tag.setPlot(info("Plot"))
    tag.setYear(number(info("Year"), int))
    tag.setRating(number(info("Rating"), float))
    tag.setDuration(number(info("Duration(mins)"), int) * 60)
    tag.setMpaa(info("Mpaa"))
    tag.setGenres([g for g in info("Genre").split(" / ") if g])
    tag.setTrailer(info("Trailer"))
    tag.setUniqueIDs({"tmdb": info("UniqueID(tmdb)")}, "tmdb")
    xbmc.executebuiltin("Dialog.Close(movieinformation,true)", True)
    xbmcgui.Dialog().info(item)


def playable(info):
    """Red Light's parameters for the film or episode, or None for anything else (a series, a button)."""
    kind = info("DBType")
    if kind == "movie":
        found = {"media_type": "movie", "tmdb_id": info("UniqueID(tmdb)")}
    elif kind == "episode":
        # An episode's own TMDb number isn't the series number that Red Light needs.
        link = parse_qs(urlsplit(info("FileNameAndPath")).query)
        show = info("UniqueID(tvshow.tmdb)") or link.get("tmdb_id", [""])[0]
        found = {"media_type": "episode", "tmdb_id": show, "season": info("Season"), "episode": info("Episode")}
    else:
        return None
    return found if all(value.isdigit() for name, value in found.items() if name != "media_type") else None


def play(found, autoplay):
    """autoplay=True starts the best source within Red Light's size limit; False shows its source list."""
    if not xbmc.getCondVisibility("System.AddonIsEnabled(%s)" % RED_LIGHT):
        xbmcgui.Dialog().ok("Hazza", "Red Light isn't installed, so this can't play.")
        return
    limit = xbmc.getInfoLabel("Window(home).Property(redlight.autoplay.%s_size_max)" % found["media_type"])
    if autoplay and limit in ("", "0"):
        xbmcgui.Dialog().notification("Hazza", "Set a size limit in Hazza settings", xbmcgui.NOTIFICATION_WARNING)
    link = urlencode({"mode": "playback.media", **found, "autoplay": "true" if autoplay else "false"})
    xbmc.log("[Hazza] Red Light: " + link, xbmc.LOGINFO)
    xbmc.executebuiltin("Dialog.Close(movieinformation,true)", True)
    progress.make_way()
    xbmc.executebuiltin("RunPlugin(plugin://%s/?%s)" % (RED_LIGHT, link))


def card(info, kind, tmdb_id, title):
    """The open title as it will look on the Favourites tab. What the title page had to look up is in list 5900."""
    looked_up = reader("5900")
    same = looked_up("UniqueID(tmdb)") == tmdb_id  # the list can still hold the title before this one

    def find(name):
        return info(name) or (looked_up(name) if same else "")

    found = {
        "kind": kind, "tmdb": tmdb_id, "title": title, "label": title,
        "path": info("FileNameAndPath") or info("FolderPath"),
        "plot": info("Plot"), "year": number(info("Year"), int), "rating": number(info("Rating"), float),
        "runtime": number(find("Duration(mins)"), int) * 60, "mpaa": find("Mpaa"),
        "genre": [genre for genre in info("Genre").split(" / ") if genre], "trailer": find("Trailer"),
        "seasons": find("Property(TotalSeasons)"),
        "art": rows.pictures({name: find("Art(%s)" % name) for name in ("poster", "fanart", "clearlogo")})}
    return {name: value for name, value in found.items() if value}


def favourite():
    """The title page's Favourites button: adds at once, asks before removing."""
    info = reader()
    kind, tmdb_id, title = info("DBType"), info("UniqueID(tmdb)"), info("Title") or info("Label")
    if kind not in favourites.KINDS or not tmdb_id.isdigit():
        return
    try:
        if (kind, tmdb_id) not in [row[:2] for row in favourites.load()]:
            favourites.remember(card(info, kind, tmdb_id, title))
            favourites.add(kind, tmdb_id, title)
        elif xbmcgui.Dialog().yesno(title, "Remove from Favourites?", nolabel="Keep", yeslabel="Remove"):
            favourites.remove(kind, tmdb_id)
        else:
            return
        favourites.publish(favourites.load())  # this also makes the rows on the Favourites tab load again
    except sqlite3.Error as error:
        # The database isn't what Hazza expects, so leave it to Red Light
        xbmc.log("[Hazza] favourites: %s" % error, xbmc.LOGWARNING)
        link = urlencode({"mode": "favorites_manager_choice", "media_type": kind, "tmdb_id": tmdb_id, "title": title})
        xbmc.executebuiltin("RunPlugin(plugin://%s/?%s)" % (RED_LIGHT, link))


def remove():
    """The title page's Remove from Continue Watching button."""
    info = reader()
    found = playable(info)
    if not found:
        return
    title = info("TVShowTitle") or info("Title") or info("Label")
    if xbmcgui.Dialog().yesno(title, "Remove from Continue Watching? It comes back if you watch it again.",
                              nolabel="Keep", yeslabel="Remove"):
        xbmc.executebuiltin("Dialog.Close(movieinformation,true)", True)
        progress.remove("movie" if found["media_type"] == "movie" else "tvshow", found["tmdb_id"])


def hold():
    found = None
    if xbmc.getSkinDir() == "skin.hazza":
        focused = xbmc.getInfoLabel("System.CurrentControlID")
        if not xbmc.getCondVisibility("Window.IsActive(movieinformation)"):
            found = playable(reader(focused))
        elif focused == TITLE_PLAY:
            found = playable(reader())
        elif focused in TITLE_LISTS:
            found = playable(reader(focused))
    if found:
        play(found, autoplay=False)
    else:
        xbmc.executebuiltin("Action(ContextMenu)")


def main(action="", list_id=""):
    if action == "open_title" and list_id.isdigit():
        open_title(list_id)
    elif action == "hold":
        hold()
    elif action == "favourite":
        favourite()
    elif action in ("progress", "remove"):
        try:
            remove() if action == "remove" else progress.after_playing()
        except sqlite3.Error as error:
            xbmc.log("[Hazza] progress: %s" % error, xbmc.LOGWARNING)
    elif action == "type":
        import search
        search.type_it()
    elif action == "reroll":
        variety.roll(now=True)
        xbmc.executebuiltin("SetProperty(Hazza.Row.home,1,home)")
        xbmcgui.Dialog().notification("Hazza", "Home has new rows", time=3000, sound=False)
    elif action in ("play", "sources") and (list_id.isdigit() or not list_id):
        found = playable(reader(list_id))
        if found:
            play(found, autoplay=action == "play")
        else:
            xbmcgui.Dialog().notification("Hazza", "This title can't be played yet.", xbmcgui.NOTIFICATION_WARNING)


main(*sys.argv[1:3])
