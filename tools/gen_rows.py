"""Turns the row table below into xml/Includes_HazzaRows.xml. Edit ROWS, run this, reload the skin.

Every path was checked against TMDb Helper 5.4.16 and Red Light 3.3.9 (see docs/PHASE0_REPORT.md).
"""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent.parent / "src/skin.hazza/xml/Includes_HazzaRows.xml"
TMDB = "plugin://plugin.video.themoviedb.helper/?"
RED = "plugin://plugin.video.redlight/?"
TAIL = "&fanarttv=true&nextpage=false&widget=true"  # fanarttv=true also brings logo, trailer and runtime
FIRST_YEAR, LAST_YEAR = 1970, 2039


def prop(name):
    return f"Window(home).Property(Hazza.{name})"


def tmdb(info, kind, extra=""):
    return f"{TMDB}info={info}&tmdb_type={kind}{extra}{TAIL}"


def disc(kind, extra):
    return tmdb("discover", kind, "&" + extra + "&sort_by=popularity.desc")


def genre(kind, gid, votes=200, varies=True):
    # Without with_id=True, TMDb Helper reads the number as a genre *name* and finds nothing
    return disc(kind, f"with_genres={gid}&with_id=True&vote_count.gte={votes}"
                + (page("movies" if kind == "movie" else "tv") if varies else ""))


YEAR = f"$INFO[{prop('Year')}]"
FIND = "$INFO[Skin.String(Hazza.Search)]"
# Red Light's own lists, which need no account: (Skin setting that says there is something to show, title, path),
# then the stand-in for when there isn't. The helper's progress.py keeps those settings up to date.
CONTINUE = (("Hazza.Continue", "Continue Watching", RED + "mode=build_continue_watching"),
            ("Trending Films", tmdb("trending_week", "movie")))
FILMS = (("Hazza.Films", "Continue Watching", RED + "mode=build_movie_list&action=in_progress_movies"),
         ("Trending Films", tmdb("trending_week", "movie")))
NEXT_UP = (("Hazza.NextUp", "Next Up", RED + "mode=build_next_episode"),
           ("Trending TV", tmdb("trending_week", "tv")))


def page(name):
    # The helper picks a different page for each visit
    return f"&page=$INFO[{prop('Page.' + name)}]"


ROWS = {
    "home": [
        (CONTINUE, "large"),
        ("Trending TV", tmdb("trending_week", "tv"), "large"),
        # Rows 3 to 12 are picked by the helper (variety.py) for each visit. These show the first time only.
        ("Critically Acclaimed", disc("movie", "vote_average.gte=7.5&vote_count.gte=2000")),
        ("Popular TV", disc("tv", "vote_average.gte=7&vote_count.gte=500")),
        ("Hidden Gems", disc("movie", "vote_average.gte=7&vote_count.gte=200&vote_count.lte=2000")),
        ("Action", genre("movie", 28, varies=False)),
        ("Comedy TV", genre("tv", 35, varies=False)),
        ("Best of the 1990s", disc("movie", "primary_release_date.gte=1990-01-01&primary_release_date.lte=1999-12-31&vote_average.gte=7&vote_count.gte=1000")),
        ("Thrillers", genre("movie", 53, varies=False)),
        ("Crime TV", genre("tv", 80, varies=False)),
        ("Science Fiction", genre("movie", 878, varies=False)),
        ("Drama TV", genre("tv", 18, varies=False)),
    ],
    "movies": [
        (FILMS, "large"),
        ("Popular Today", tmdb("trending_day", "movie")),
        ("Rated Highly", disc("movie", "vote_average.gte=6.5&vote_count.gte=500" + page("rated_movies"))),
        ("Action", genre("movie", 28)),
        ("Comedy", genre("movie", 35)),
        ("Drama", genre("movie", 18)),
        ("Thriller", genre("movie", 53)),
        ("Science Fiction", genre("movie", 878)),
        ("Horror", genre("movie", 27)),
        ("Crime", genre("movie", 80)),
        ("Animation", genre("movie", 16)),
        ("Documentary", genre("movie", 99, 50)),
    ],
    "tv": [
        (NEXT_UP, "large"),
        ("Popular Today", tmdb("trending_day", "tv")),
        ("Rated Highly", disc("tv", "vote_average.gte=6.5&vote_count.gte=300" + page("rated_tv"))),
        ("Action & Adventure", genre("tv", 10759)),
        ("Comedy", genre("tv", 35)),
        ("Drama", genre("tv", 18)),
        ("Crime", genre("tv", 80)),
        ("Sci-Fi & Fantasy", genre("tv", 10765)),
        ("Animation", genre("tv", 16)),
        ("Documentary", genre("tv", 99, 20)),
        ("Mystery", genre("tv", 9648)),
        ("Family", genre("tv", 10751, 100)),
    ],
    "favourites": [
        ("Movies", RED + "mode=build_movie_list&action=favorites_movies"),
        ("TV", RED + "mode=build_tvshow_list&action=favorites_tvshows"),
        ("Based on your Faves", "plugin://script.hazza.helper/?info=based_on_faves"),
    ],
    "years": [
        (f"Movies from {YEAR}", disc("movie", f"primary_release_year={YEAR}&vote_count.gte=20")),
        (f"TV from {YEAR}", disc("tv", f"first_air_date_year={YEAR}&vote_count.gte=5")),
    ],
    "search": [
        ("Movies", tmdb("search", "movie", f"&query={FIND}")),
        ("TV", tmdb("search", "tv", f"&query={FIND}")),
    ],
}
PITCH = {"large": 372, "poster": 410}       # row height including its title and the gap below
ABOVE = {"years": 5552, "search": 5651}     # what Up reaches from a tab's first row, if not the nav
# Favourites rows can be empty, so Up and Down step over them: row -> (when to use the normal target, or else this one)
SKIP_UP = {("favourites", 2): ("$EXP[HazzaFavMovies]", 9004), ("favourites", 3): ("$EXP[HazzaFavTV]", 5401)}
SKIP_DOWN = {("favourites", 1): ("$EXP[HazzaFavTV]", 5403)}
# Tabs that follow the "rows" setting (8, 10 or 12), and what must be true for a row past each limit
COUNTED = ("home", "movies", "tv")
LIMITS = {8: "$EXP[HazzaRows10]", 10: "$EXP[HazzaRows12]"}
PICKED = range(3, 13)                       # the Home rows that the helper picks
FIRST = {"favourites": "$VAR[HazzaFirstFav]"}  # the row a tab opens on, if not 1
GATE = {"search": " + !String.IsEmpty(Skin.String(Hazza.Search))",
        "years": f" + !String.IsEmpty({prop('Year')})"}


# A new year starts with short rows again
SHORT = "".join(f"\t\t\t\t<onclick>ClearProperty({name},home)</onclick>\n"
                for name in ("Hazza.More.5501", "Hazza.More.5502", "Hazza.MoreRow"))


def variable(name, *values):
    body = "".join(f'\t\t<value{f' condition="{c}"' if c else ""}>{escape(v)}</value>\n' for c, v in values)
    return f'\t<variable name="{name}">\n{body}\t</variable>\n'


def include(name, params, extra="", depth=3):
    pad = "\t" * depth
    body = "".join(f'{pad}\t<param name="{k}" value="{escape(str(v), {chr(34): "&quot;"})}" />\n'
                   for k, v in params.items())
    return f'{pad}<include content="{name}">\n{body}{extra}{pad}</include>\n'


def build_tab(number, tab, rows, variables):
    gid, row_prop, count = 5000 + number * 100, prop(f"Row.{tab}"), len(rows)
    lists, heroes, tops, y = "", "", [], 0
    for r, (title, *rest) in enumerate(rows, 1):
        cid = gid + r
        # Only the open tab's rows near the focused one get a path. Hiding a row isn't enough:
        # Kodi loads every list in a window when it opens, visible or not.
        near = f"Integer.IsLessOrEqual({row_prop},{r + 1})"
        if r > 2:
            near += (f" + [Integer.IsGreaterOrEqual({row_prop},{r - 1}) | "
                     f"[!$EXP[HazzaLite] + Integer.IsGreaterOrEqual({row_prop},{r - 2})]]")
        if tab == "favourites":
            near = f"Integer.IsGreater({row_prop},0)"     # only three rows, so load them all
        near += GATE.get(tab, "")
        if tab in COUNTED and r > 8:
            near += " + " + LIMITS[8 if r < 11 else 10]
        load = f"String.IsEqual({prop('Tab')},{tab}) + {near}"
        style = rest[1] if len(rest) > 1 else rest[0] if isinstance(title, tuple) else "poster"
        if isinstance(title, tuple):
            (setting, label1, path1), (label2, path2) = title
            ready = f"!String.IsEmpty(Skin.String({setting}))"
        elif tab == "home" and r in PICKED:
            label1, path1 = f"$INFO[{prop(f'Home.{r}.Title')}]", f"$INFO[{prop(f'Home.{r}.Path')}]"
            ready, label2, path2 = f"!String.IsEmpty({prop(f'Home.{r}.Path')})", title, rest[0]
        else:
            ready, label, paths = "", title, ((load, rest[0]),)
        if ready:
            label = f"$VAR[HazzaLabel_{cid}]"
            variables.append(variable(f"HazzaLabel_{cid}", (ready, label1), ("", label2)))
            paths = ((f"{load} + {ready}", path1), (load, path2))
        # At a row's end, the hazza_more timer (Timers.xml) asks for more pages of that one row
        more = f"&length=$INFO[{prop(f'More.{cid}')}]"
        paths = [(when, path if path.startswith(RED) else path + more) for when, path in paths]
        variables.append(variable(f"HazzaPath_{cid}", *paths))
        lists += include(f"HazzaRow_{style}", {
            "id": cid, "top": y, "label": label, "path": f"$VAR[HazzaPath_{cid}]", "near": near,
            "row": r, "prop": row_prop, "rowname": f"Hazza.Row.{tab}",
            "nav": 9000 + number, "up": cid - 1 if r > 1 else ABOVE.get(tab, 9000 + number), "down": cid + 1 if r < count else cid,
            **dict(zip(("up_if", "up_else"), SKIP_UP.get((tab, r), ("true", cid)))),
            **dict(zip(("down_if", "down_else"), SKIP_DOWN.get((tab, r), (LIMITS.get(r, "true") if tab in COUNTED and r < count else "true", cid)))),
            "first": FIRST.get(tab, 1)}, depth=4)
        heroes += include("HazzaHeroCompact" if tab in ABOVE else "HazzaHero",
                          {"id": cid, "when": f"Integer.IsEqual({row_prop},{r})"})
        tops.append(y)
        y += PITCH[style]
    slides = "".join(
        f'\t\t\t\t<animation effect="slide" end="0,-{tops[r] - tops[r - 1]}" time="200" tween="cubic" easing="out" '
        f'condition="Integer.IsGreaterOrEqual({row_prop},{r + 1})">Conditional</animation>\n' for r in range(1, count))

    def guard(suffix, top, height, icon_top, angle, step, more):
        """Mouse only: covers the hero or the peeking row, so hovering there can't make rows run away."""
        clicks = "".join(f'\t\t\t\t<onclick condition="Integer.IsEqual({row_prop},{r})">SetFocus({gid + r + step})</onclick>\n'
                         for r in range(1, count + 1) if 1 <= r + step <= count)
        return include("HazzaMouseGuard", {"id": gid + suffix, "top": top, "height": height, "icon_top": icon_top,
                                           "angle": angle, "group": gid, "nav": 9000 + number, "more": more,
                                           "rowname": f"Hazza.Row.{tab}", "first": FIRST.get(tab, 1)}, clicks)

    top, height = (250, 200) if tab in ABOVE else (130, 320)
    return (f'\t<include name="HazzaTab_{tab}">\n\t\t<control type="group" id="{gid}">\n'
            f'\t\t\t<defaultcontrol>{gid + 1}</defaultcontrol>\n'
            f'\t\t\t<visible>String.IsEqual({prop("Tab")},{tab})</visible>\n'
            f'\t\t\t<animation effect="fade" start="0" end="100" time="150">Visible</animation>\n{heroes}'
            f'\t\t\t<control type="group">\n\t\t\t\t<top>462</top>\n{slides}{lists}\t\t\t</control>\n'
            + guard(91, top, height, 420, -90, -1, f"Integer.IsGreater({row_prop},1)")
            + guard(92, 880, 200, 1030, 90, 1, (f"[Integer.IsLess({row_prop},8) | [Integer.IsLess({row_prop},10) + {LIMITS[8]}] | [Integer.IsLess({row_prop},{count}) + {LIMITS[10]}]]"
                                             if tab in COUNTED else f"Integer.IsLess({row_prop},{count})")
                    + (f" + Integer.IsGreater(Container({gid + 2}).NumItems,0)" if count == 2 else ""))
            + f'\t\t\t<include>HazzaExtras_{tab}</include>\n\t\t</control>\n\t</include>\n')


def main():
    variables = []
    tabs = "".join(build_tab(n, tab, rows, variables) for n, (tab, rows) in enumerate(ROWS.items(), 1))
    now = "Integer.IsGreaterOrEqual(System.Date(yyyy),{})"
    decades = range(LAST_YEAR // 10 * 10, FIRST_YEAR - 1, -10)
    years = "".join(
        f'\t\t\t<item>\n\t\t\t\t<label>$NUMBER[{v}]</label>\n\t\t\t\t<onclick>SetProperty(Hazza.Year,{v},home)</onclick>\n'
        f'\t\t\t\t<onclick>SetProperty(Hazza.Row.years,1,home)</onclick>\n' + SHORT
        + f'\t\t\t\t<visible>String.IsEqual({prop("Decade")},{v // 10 * 10}) + {now.format(v)}</visible>\n\t\t\t</item>\n'
        for v in range(LAST_YEAR, FIRST_YEAR - 1, -1))
    chips = "".join(
        f'\t\t\t<item>\n\t\t\t\t<label>{d}s</label>\n\t\t\t\t<property name="decade">$NUMBER[{d}]</property>\n'
        f'\t\t\t\t<onclick>SetProperty(Hazza.Decade,{d},home)</onclick>\n'
        # Then its latest year, and on to that year's first film
        f'\t\t\t\t<onclick condition="{now.format(d + 9)}">SetProperty(Hazza.Year,{d + 9},home)</onclick>\n'
        f'\t\t\t\t<onclick condition="!{now.format(d + 9)}">SetProperty(Hazza.Year,$INFO[System.Date(yyyy)],home)</onclick>\n'
        f'\t\t\t\t<onclick>SetProperty(Hazza.Row.years,1,home)</onclick>\n' + SHORT
        + f'\t\t\t\t<onclick>SetFocus(5552,0,absolute)</onclick>\n'
        f'\t\t\t\t<onclick>SetFocus(5501,0,absolute)</onclick>\n'
        f'\t\t\t\t<visible>{now.format(d)}</visible>\n\t\t\t</item>\n' for d in decades)
    this_decade = "".join(f'\t\t<value condition="{now.format(d)}">{d}</value>\n' for d in decades)
    OUT.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!-- Generated by tools/gen_rows.py: change the table there, not this file -->\n<includes>\n'
        + "".join(variables) + f'\t<variable name="HazzaThisDecade">\n{this_decade}\t</variable>\n' + tabs
        + f'\t<include name="HazzaYearItems">\n\t\t<content>\n{years}\t\t</content>\n\t</include>\n'
        + f'\t<include name="HazzaDecadeItems">\n\t\t<content>\n{chips}\t\t</content>\n\t</include>\n</includes>\n',
        encoding="utf-8")
    print(OUT.name, OUT.stat().st_size, "bytes,", sum(map(len, ROWS.values())), "rows")


if __name__ == "__main__":
    main()
