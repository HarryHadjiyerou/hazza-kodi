"""The "Based on your Faves" row: recommendations for a few of your favourites, mixed. The favourites change daily."""
import random
import time
from itertools import zip_longest

import favourites
import rows

SEEDS = 4


def seeds(owned):
    """The lists that today's row is made from. The newest favourite always counts; the others are drawn afresh."""
    chosen = owned[:1] + random.Random(time.strftime("%Y-%m-%d")).sample(owned[1:], min(SEEDS - 1, max(len(owned) - 1, 0)))
    return ["info=recommendations&tmdb_type=%s&tmdb_id=%s" % ("movie" if kind == "movie" else "tv", tmdb_id)
            for kind, tmdb_id, _ in chosen]


def mix(lists, owned):
    """One title from each favourite in turn, with titles that several favourites share first."""
    shared = {}
    for item in (i for group in zip_longest(*lists) for i in group if i):
        key = "%s:%s" % (item["kind"], item["tmdb"])
        if key not in owned:
            shared.setdefault(key, [item, 0])[1] += 1
    return [item for item, _ in sorted(shared.values(), key=lambda pair: -pair[1])]


def based_on():
    owned = favourites.load()
    wanted = seeds(owned)
    ready = [saved[0] for saved in map(rows.read, wanted) if saved]
    if wanted and not ready:  # fetch one now; the service gets the others ready
        ready = [rows.load(wanted[0])]
    return mix(ready, {"%s:%s" % row[:2] for row in owned})
