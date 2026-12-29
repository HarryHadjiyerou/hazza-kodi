"""The skin's rows.

plugin://script.hazza.helper/row/?<TMDb Helper's own parameters>[&length=<how many pages>]   see rows.py
plugin://script.hazza.helper/?info=progress&list=<continue|films|nextup>                      see progress.py
plugin://script.hazza.helper/?info=search&kind=<movie|tvshow>&query=<text>                    see search.py
plugin://script.hazza.helper/?info=favourites&kind=<movie|tvshow>                             see favourites.py
plugin://script.hazza.helper/?info=based_on_faves[&length=<how many lots of 20>]              see faves.py
"""
import sys

# Every row starts Python afresh, so starting has to be quick: look for Python's own modules before those of other
# add-ons. (Kodi's "reuselanguageinvoker" is quicker still, but it crashed Kodi when several rows loaded at once.)
sys.path.sort(key=lambda path: "script.module." in path)

import re

import xbmc
import xbmcgui
import xbmcplugin

import rows


def items(path, query):
    length = re.search(r"&length=(\d+)", query)
    length = int(length.group(1)) if length else 1
    query = re.sub(r"&(length|again)=\d*", "", query)
    if path.endswith("/row/"):
        return rows.pages(re.sub(r"&page=(?=&|$)", "", query), length)
    if "info=progress" in query:
        kept = rows.read_progress().get("lists", {}).get(re.search(r"&list=(\w*)", query).group(1), [])
        return [{**item, "continuing": True} for item in kept]
    import sqlite3  # these are slow to load, and most rows do without

    import favourites
    try:
        if "info=favourites" in query:
            favourites.publish(favourites.load())  # they may have changed in Red Light
            return favourites.row("movie" if "kind=movie" in query else "tvshow")
        if "info=based_on_faves" in query:
            import faves
            return faves.based_on()[:20 * length]
    except sqlite3.Error as error:
        xbmc.log("[Hazza] favourites: %s" % error, xbmc.LOGWARNING)
    return []


def main():
    handle, query = int(sys.argv[1]), sys.argv[2].lstrip("?")
    searched = re.match(r"info=search&kind=(\w+)&query=(.*?)(?:&full=.*)?$", query)
    if searched:
        import search
        xbmcplugin.addDirectoryItems(handle, [rows.list_item(item) for item in search.results(*searched.groups())])
    elif query:
        xbmcplugin.addDirectoryItems(handle, [rows.list_item(item) for item in items(sys.argv[0], query)])
    else:
        for title, info in (("Favourite films", "favourites&kind=movie"), ("Favourite TV", "favourites&kind=tvshow"),
                            ("Based on your Faves", "based_on_faves")):
            xbmcplugin.addDirectoryItem(handle, "plugin://script.hazza.helper/?info=" + info, xbmcgui.ListItem(title), True)
    xbmcplugin.setContent(handle, "videos")
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)
    if searched:
        search.carry_on(*searched.groups())


main()
