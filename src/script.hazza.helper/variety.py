"""Picks Home's rows, and which page the Movies and TV rows open on, so each visit looks different.

The picks go into skin settings and are used the next time Kodi starts, so Home never has to wait for this.
"""
import json
import os
import random
import sqlite3

import xbmc
import xbmcgui
import xbmcvfs

import favourites
import progress
import rows as store

HISTORY = "special://profile/addon_data/script.hazza.helper/history.json"
FIRST, SLOTS = 3, 10  # Home's rows 3 to 12; the first two stay put
GENRES = [  # title, kind, TMDb number, fewest votes, last page that is always full
    ("Action", "movie", 28, 200, 6), ("Adventure", "movie", 12, 200, 6), ("Animation", "movie", 16, 200, 5),
    ("Comedy", "movie", 35, 200, 6), ("Crime", "movie", 80, 200, 6), ("Documentary", "movie", 99, 50, 4),
    ("Drama", "movie", 18, 200, 6), ("Family", "movie", 10751, 200, 6), ("Fantasy", "movie", 14, 200, 6),
    ("History", "movie", 36, 200, 4), ("Horror", "movie", 27, 200, 6), ("Mystery", "movie", 9648, 200, 6),
    ("Romance", "movie", 10749, 200, 6), ("Science Fiction", "movie", 878, 200, 6), ("Thrillers", "movie", 53, 200, 6),
    ("War", "movie", 10752, 200, 3),
    ("Action & Adventure TV", "tv", 10759, 200, 4), ("Animation TV", "tv", 16, 200, 4), ("Comedy TV", "tv", 35, 200, 4),
    ("Crime TV", "tv", 80, 200, 4), ("Documentary TV", "tv", 99, 20, 4), ("Drama TV", "tv", 18, 200, 6),
    ("Mystery TV", "tv", 9648, 200, 3), ("Sci-Fi & Fantasy TV", "tv", 10765, 200, 4),
]
PAGES = {"movies": 4, "tv": 3, "rated_movies": 8, "rated_tv": 6}  # shared by the Movies and TV tabs' own rows


def discover(kind, query, page, sort="popularity.desc"):
    return "%sinfo=discover&tmdb_type=%s&%s&sort_by=%s&page=%d" % (store.ROW, kind, query, sort, page)


def genre(entry, page, by_rating=False):
    title, kind, number, votes, _ = entry
    query = "with_genres=%d&with_id=True&vote_count.gte=%d" % (number, votes)
    return title, discover(kind, query, page, "vote_average.desc" if by_rating else "popularity.desc")


def decade(kind, start, page):
    field = "primary_release_date" if kind == "movie" else "first_air_date"
    return ("Best of the %ds" % start if kind == "movie" else "TV of the %ds" % start,
            discover(kind, "%s.gte=%d-01-01&%s.lte=%d-12-31&vote_average.gte=7&vote_count.gte=%d"
                     % (field, start, field, start + 9, 1000 if kind == "movie" else 100), page))


def specials(rng):
    """One of each: hidden gems, acclaimed, highly rated and a decade."""
    acclaimed = ("Critically Acclaimed", discover("movie", "vote_average.gte=7.5&vote_count.gte=2000", rng.randint(1, 12)))
    gems = ("Hidden Gems", discover("movie", "vote_average.gte=7&vote_count.gte=200&vote_count.lte=2000", rng.randint(1, 12)))
    rated = rng.choice([
        ("Rated Highly", discover("movie", "vote_average.gte=6.5&vote_count.gte=500", rng.randint(1, 15))),
        ("Popular TV", discover("tv", "vote_average.gte=7&vote_count.gte=500", rng.randint(1, 6)))])
    kind = rng.choice(["movie", "tv"])
    return [acclaimed, gems, rated, decade(kind, rng.choice([1980, 1990, 2000, 2010] if kind == "movie" else [1990, 2000, 2010]),
                                           rng.randint(1, 3 if kind == "movie" else 2))]


def because(rng):
    """Up to two rows built on what was watched lately, or on favourites when nothing was."""
    rows, used = [], set()
    for load, words, newest in ((progress.history, "Because you watched ", 25), (favourites.load, "More like ", 50)):
        try:
            found = [item for item in load()[:newest] if item[2] and item[:2] not in used]
        except sqlite3.Error as error:
            xbmc.log("[Hazza] rows: %s" % error, xbmc.LOGINFO)
            continue
        for kind, tmdb_id, title in rng.sample(found, min(2 - len(rows), len(found))):
            used.add((kind, tmdb_id))
            rows.append((words + title, "%sinfo=recommendations&tmdb_type=%s&tmdb_id=%s"
                         % (store.ROW, "movie" if kind == "movie" else "tv", tmdb_id)))
    return rows


def pick(rng, recent):
    """(rows, genre picks). A genre isn't used twice in one visit, nor on the same page as in the last two."""
    rows, picks = because(rng) + specials(rng), []
    for entry in rng.sample(GENRES, len(GENRES)):
        name = entry[0].replace(" TV", "").replace("Science Fiction", "Sci-Fi & Fantasy")
        if len(rows) == SLOTS:
            break
        if name in [p.split(":")[0] for p in picks]:
            continue
        by_rating = rng.random() < 0.3
        pages = [p for p in range(1, (3 if by_rating else entry[4]) + 1)
                 if "%s:%s:%s:%d" % (name, entry[1], by_rating, p) not in recent]
        page = rng.choice(pages or [1])
        picks.append("%s:%s:%s:%d" % (name, entry[1], by_rating, page))
        rows.append(genre(entry, page, by_rating))
    rng.shuffle(rows)
    return rows, picks


def read_history():
    try:
        with xbmcvfs.File(HISTORY) as f:
            found = json.loads(f.read())
        return [visit for visit in found if isinstance(visit, list)]
    except (ValueError, TypeError):
        return []


def current():
    """The skin settings that decide which rows this visit has."""
    names = ["Hazza.Home.%d.Path" % slot for slot in range(FIRST, FIRST + SLOTS)] + ["Hazza.Page." + name for name in PAGES]
    return {name: xbmc.getInfoLabel("Skin.String(%s)" % name) for name in names}


def lists(values):
    """What the rows of Home, Movies and TV load, in that order: {TMDb Helper parameters: pictures on the cards}."""
    with open(os.path.join(os.path.dirname(__file__), "resources", "rows.json"), encoding="utf-8") as f:
        fixed = json.load(f)
    picked = [values.get("Hazza.Home.%d.Path" % slot, "") for slot in range(FIRST, FIRST + SLOTS)]
    if all(path.startswith(store.ROW) for path in picked):
        fixed["home"] = fixed["home"][:FIRST - 1] + [[path[len(store.ROW):], "poster"] for path in picked]
    found = {}
    for tab in ("home", "movies", "tv"):
        for query, style in fixed[tab]:
            for name in PAGES:
                query = query.replace("{%s}" % name, values.get("Hazza.Page." + name) or "1")
            found.setdefault(query, ("card", "clearlogo") if style == "large" else ("poster",))
    return found


def roll(now=False):
    """Stores fresh picks for the next start and returns them; now=True also puts them on screen."""
    if xbmc.getSkinDir() != "skin.hazza":
        return {}
    rng, past = random.Random(), read_history()
    rows, picks = pick(rng, sum(past, []))
    values = {}
    for slot, (title, path) in enumerate(rows, FIRST):
        values["Hazza.Home.%d.Title" % slot] = title.replace('"', "'")
        values["Hazza.Home.%d.Path" % slot] = path
    for name, last in PAGES.items():
        old = xbmc.getInfoLabel("Skin.String(Hazza.Page.%s)" % name)
        values["Hazza.Page." + name] = str(rng.choice([p for p in range(1, last + 1) if str(p) != old]))
    home = xbmcgui.Window(10000)
    if now:  # rows that had been scrolled on start short again
        home.clearProperty("Hazza.More." + home.getProperty("Hazza.MoreRow"))
        home.clearProperty("Hazza.MoreRow")
    for name, value in values.items():
        xbmc.executebuiltin('Skin.SetString(%s,"%s")' % (name, value))
        if now:
            home.setProperty(name, value)
    xbmcvfs.mkdirs(HISTORY.rsplit("/", 1)[0] + "/")
    with xbmcvfs.File(HISTORY, "w") as f:
        f.write(json.dumps((past + [picks])[-2:]))
    xbmc.log("[Hazza] rows for %s: %s" % ("now" if now else "next start", ", ".join(title for title, _ in rows)), xbmc.LOGINFO)
    return values
