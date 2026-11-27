"""Downloads every Pokémon from PokeAPI once, then caches it in pokedex_cache.json."""
import itertools
import json
import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

API = "https://pokeapi.co/api/v2"
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pokedex_cache.json")
GEN_NUMBER = {f"generation-{r}": n for n, r in enumerate(
    ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix"], start=1)}


def pretty(slug):
    return slug.replace("-", " ").title()


def tail_id(url):
    return int(url.rstrip("/").split("/")[-1])


def english(items, key):
    return next((i[key] for i in items if i["language"]["name"] == "en"), "")


class PokeAPIClient:
    def __init__(self, retries=4):
        self.__retries = retries  # encapsulated setting

    def get(self, path):
        url = path if path.startswith("http") else f"{API}/{path}"
        for attempt in range(self.__retries):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "pokedex-project"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    return json.load(resp)
            except Exception:
                if attempt == self.__retries - 1:
                    raise
                time.sleep(1.5 * (attempt + 1))


def describe_evolution(details):
    """Turn PokeAPI evolution_details into readable text, e.g. 'Level 16' or 'Thunder Stone'."""
    options = []
    for d in details:
        trig = d["trigger"]["name"]
        if d.get("item"):
            base = pretty(d["item"]["name"])
        elif trig == "trade":
            base = "Trade"
        elif d.get("min_level"):
            base = f"Level {d['min_level']}"
        elif trig in ("level-up", "use-item"):
            base = "Level up"
        else:
            base = pretty(trig)
        extra = []
        if d.get("min_happiness"): extra.append("high friendship")
        if d.get("min_affection"): extra.append("high affection")
        if d.get("min_beauty"): extra.append("high beauty")
        if d.get("time_of_day"): extra.append(d["time_of_day"] + "time" if d["time_of_day"] == "day" else d["time_of_day"])
        if d.get("held_item"): extra.append("holding " + pretty(d["held_item"]["name"]))
        if d.get("known_move"): extra.append("knowing " + pretty(d["known_move"]["name"]))
        if d.get("known_move_type"): extra.append(f"knowing a {pretty(d['known_move_type']['name'])}-type move")
        if d.get("location"): extra.append("at " + pretty(d["location"]["name"]))
        if d.get("gender"): extra.append("female" if d["gender"] == 1 else "male")
        if d.get("needs_overworld_rain"): extra.append("while raining")
        if d.get("party_species"): extra.append(f"with {pretty(d['party_species']['name'])} in party")
        if d.get("party_type"): extra.append(f"with a {pretty(d['party_type']['name'])}-type in party")
        if d.get("turn_upside_down"): extra.append("console upside down")
        stats = d.get("relative_physical_stats")
        if stats is not None:
            extra.append({1: "Attack > Defense", -1: "Defense > Attack", 0: "Attack = Defense"}[stats])
        options.append(", ".join([base] + extra))
    return " or ".join(dict.fromkeys(options))


class DatasetBuilder:
    def __init__(self, client, workers=16):
        self.__client = client
        self.__workers = workers
        self.__counter = itertools.count(1)

    def build(self):
        listing = self.__client.get("pokemon-species/?limit=3000")
        ids = sorted(tail_id(s["url"]) for s in listing["results"])
        print(f"Downloading {len(ids)} Pokémon from PokeAPI (first run only)...", flush=True)
        with ThreadPoolExecutor(self.__workers) as pool:
            rows = list(pool.map(lambda i: self.__fetch_one(i, len(ids)), ids))
        chains = sorted({r.pop("_chain") for r in rows})
        print(f"Downloading {len(chains)} evolution chains...", flush=True)
        with ThreadPoolExecutor(self.__workers) as pool:
            trees = list(pool.map(self.__client.get, chains))
        links = {}
        for tree in trees:
            self.__walk(tree["chain"], 0, links)
        for r in rows:
            r["evolves_from"], r["method"] = links.get(r["id"], (0, ""))
        return rows

    def __fetch_one(self, dex_id, total):
        sp = self.__client.get(f"pokemon-species/{dex_id}/")
        default = next(v for v in sp["varieties"] if v["is_default"])["pokemon"]["url"]
        p = self.__client.get(default)
        n = next(self.__counter)
        if n % 100 == 0:
            print(f"  {n}/{total}", flush=True)
        flavor = english(sp["flavor_text_entries"][::-1], "flavor_text").replace("\u00ad", "")
        rarity = ("mythical" if sp["is_mythical"] else "legendary" if sp["is_legendary"]
                  else "baby" if sp["is_baby"] else "regular")
        return {
            "id": sp["id"],
            "name": english(sp["names"], "name") or pretty(sp["name"]),
            "types": [t["type"]["name"].title() for t in sorted(p["types"], key=lambda t: t["slot"])],
            "stats": [s["base_stat"] for s in p["stats"]],
            "height": p["height"] / 10,
            "weight": p["weight"] / 10,
            "abilities": [pretty(a["ability"]["name"]) + (" (hidden)" if a["is_hidden"] else "")
                          for a in sorted(p["abilities"], key=lambda a: a["slot"])],
            "rarity": rarity,
            "generation": GEN_NUMBER[sp["generation"]["name"]],
            "genus": english(sp["genera"], "genus"),
            "flavor": " ".join(flavor.split()),
            "_chain": sp["evolution_chain"]["url"],
        }

    def __walk(self, node, parent, links):
        sid = tail_id(node["species"]["url"])
        if parent:
            links[sid] = (parent, describe_evolution(node["evolution_details"]))
        for child in node["evolves_to"]:
            self.__walk(child, sid, links)


def load_dataset(path=CACHE, client=None):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    rows = DatasetBuilder(client or PokeAPIClient()).build()
    with open(path, "w", encoding="utf-8") as f:  # written only if every download succeeded
        json.dump(rows, f, ensure_ascii=False)
    print(f"Saved {len(rows)} Pokémon to {path}", flush=True)
    return rows
