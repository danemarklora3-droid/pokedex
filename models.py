"""Domain model. Each of the four OOP pillars is marked with a tag:

  [ABSTRACTION]    Entity is an abstract base class; callers rely on its contract only.
  [ENCAPSULATION]  Stats, TypeChart and Pokedex hide their data behind private attributes.
  [INHERITANCE]    Baby/Legendary/MythicalPokemon extend Pokemon, which extends Entity.
  [POLYMORPHISM]   summary(), badge() and css_class() behave differently per subclass.
"""
from abc import ABC, abstractmethod


# ---------------------------------------------------------------- ABSTRACTION
class Entity(ABC):
    """Anything that can be shown in the Pokédex. Cannot be instantiated."""

    def __init__(self, name):
        self._name = name

    @property
    def name(self):
        return self._name

    @abstractmethod
    def summary(self) -> str:
        """Every concrete entity must describe itself in one line."""


# -------------------------------------------------------------- ENCAPSULATION
class Stats:
    LABELS = ("HP", "Attack", "Defense", "Sp. Atk", "Sp. Def", "Speed")

    def __init__(self, values):
        if len(values) != 6 or any(v < 0 for v in values):
            raise ValueError("Stats need six non-negative numbers")
        self.__values = tuple(values)  # name-mangled: not reachable from outside

    def items(self):
        return list(zip(self.LABELS, self.__values))

    @property
    def total(self):
        return sum(self.__values)


class TypeChart:
    """Holds the 18x18 effectiveness matrix privately; exposes queries only."""

    def __init__(self, rules):
        self.__types = list(rules)
        self.__m = {}
        for atk, (sup, nve, imm) in rules.items():
            for d in self.__types:
                self.__m[(atk, d)] = 2.0 if d in sup else 0.5 if d in nve else 0.0 if d in imm else 1.0

    @property
    def types(self):
        return list(self.__types)

    def multiplier(self, attacker, defenders):
        result = 1.0
        for d in defenders:  # dual types multiply
            result *= self.__m[(attacker, d)]
        return result

    def defense_profile(self, defenders):
        return {a: self.multiplier(a, defenders) for a in self.__types}


# ---------------------------------------------------------------- INHERITANCE
class Pokemon(Entity):
    rarity = "Regular"

    def __init__(self, id, name, types, stats, height, weight, abilities,
                 evolves_from, method, generation, genus, flavor):
        super().__init__(name)
        self.id, self.types, self.stats = id, types, stats
        self.height, self.weight, self.abilities = height, weight, abilities
        self.evolves_from, self.method = evolves_from, method
        self.generation, self.genus, self.flavor = generation, genus, flavor
        self.__evolutions = []

    @property
    def evolutions(self):
        return list(self.__evolutions)  # a copy, so callers cannot mutate the chain

    def add_evolution(self, other):
        self.__evolutions.append(other)

    # --- polymorphic hooks, overridden below ---
    def summary(self):
        return f"#{self.id:04d} {self.name}, {'/'.join(self.types)} type"

    def badge(self):
        return ""

    def css_class(self):
        return "regular"


class BabyPokemon(Pokemon):
    rarity = "Baby"

    def summary(self):
        return super().summary() + ", a baby Pokémon"

    def badge(self):
        return "Baby"

    def css_class(self):
        return "baby"


class LegendaryPokemon(Pokemon):
    rarity = "Legendary"

    def summary(self):
        return super().summary() + ", a legendary Pokémon"

    def badge(self):
        return "Legendary"

    def css_class(self):
        return "legendary"


class MythicalPokemon(Pokemon):
    rarity = "Mythical"

    def summary(self):
        return super().summary() + ", a mythical Pokémon"

    def badge(self):
        return "Mythical"

    def css_class(self):
        return "mythical"


# -------------------------------------------------------------- repository
class Pokedex:
    _FACTORY = {"regular": Pokemon, "baby": BabyPokemon,
                "legendary": LegendaryPokemon, "mythical": MythicalPokemon}

    def __init__(self, rows, chart):
        self.chart = chart
        self.__mons = {}
        for r in rows:
            data = {k: v for k, v in r.items() if k != "rarity"}
            data["stats"] = Stats(r["stats"])
            self.__mons[r["id"]] = self._FACTORY[r["rarity"]](**data)  # polymorphic construction
        for m in self.__mons.values():
            if m.evolves_from in self.__mons:
                self.__mons[m.evolves_from].add_evolution(m)

    def all(self):
        return sorted(self.__mons.values(), key=lambda m: m.id)

    def get(self, id):
        return self.__mons[id]

    def root(self, mon):
        while mon.evolves_from in self.__mons:
            mon = self.get(mon.evolves_from)
        return mon

    def search(self, query="", type_="", generation=0, rarity=""):
        q = query.strip().lower()
        return [m for m in self.all()
                if (not q or q in m.name.lower() or q.lstrip("#") == str(m.id))
                and (not type_ or type_ in m.types)
                and (not generation or m.generation == generation)
                and (not rarity or m.rarity == rarity)]
