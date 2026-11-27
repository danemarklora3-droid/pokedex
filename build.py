"""Static site generator. Run `python build.py`; the finished website is written to ./site

GitHub Pages only serves static files, so instead of answering requests live, the
Python backend renders every page ahead of time using the OOP models in models.py.
"""
import os
import shutil
from html import escape as esc

from data import TYPE_RULES
from models import Pokedex, TypeChart
from pokeapi import load_dataset

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "site")
ART = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/{}.png"
GENS = {1: "Kanto", 2: "Johto", 3: "Hoenn", 4: "Sinnoh", 5: "Unova", 6: "Kalos", 7: "Alola", 8: "Galar", 9: "Paldea"}
CLASSES = ["Regular", "Baby", "Legendary", "Mythical"]

# Small progressive enhancement: without JavaScript every Pokémon is still listed.
FILTER_JS = """<script>
const f=document.querySelector('.search'),cards=[...document.querySelectorAll('.card')],
count=document.querySelector('.count'),empty=document.querySelector('.empty');
const params=new URLSearchParams(location.search);
for(const k of ['q','type','gen','class'])if(params.get(k))f.elements[k].value=params.get(k);
function apply(){const q=f.elements.q.value.trim().toLowerCase().replace(/^#/,''),t=f.elements.type.value,
g=f.elements.gen.value,c=f.elements['class'].value;let n=0;
cards.forEach(el=>{const d=el.dataset;
const ok=(!q||d.name.includes(q)||(/^\\d+$/.test(q)&&+q==d.id))&&(!t||d.types.split(',').includes(t))&&(!g||d.gen==g)&&(!c||d.cls==c);
el.hidden=!ok;if(ok)n++});
count.textContent=n+' of '+cards.length+' Pokémon';empty.hidden=n>0}
f.addEventListener('input',apply);f.addEventListener('submit',e=>e.preventDefault());apply();
</script>"""


class SiteBuilder:
    """Turns a Pokedex into a folder of static pages. `root` is the relative path back to the site root."""

    def __init__(self, dex, out=OUT):
        self.__dex = dex
        self.__out = out

    # ---------- shared fragments ----------
    def _page(self, title, body, root=""):
        return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} | Pokédex</title><link rel="stylesheet" href="{root}style.css"></head><body>
<header><a class="brand" href="{root}index.html"><span class="lens"></span>Pokédex</a>
<nav><a href="{root}index.html">Browse</a><a href="{root}types.html">Type chart</a></nav></header>
<main>{body}</main></body></html>"""

    def _type_tag(self, t, root, suffix=""):
        return f'<a class="type t-{t}" href="{root}index.html?type={t}">{t}{suffix}</a>'

    def _badge(self, m):
        return f'<em class="badge">{m.badge()}</em>' if m.badge() else ""

    def _card(self, m):
        tags = "".join(self._type_tag(t, "") for t in m.types)
        return f"""<article class="card {m.css_class()}" data-name="{esc(m.name.lower())}" data-id="{m.id}" data-types="{','.join(m.types)}" data-gen="{m.generation}" data-cls="{m.rarity}">
<a class="art" href="pokemon/{m.id}.html"><img loading="lazy" src="{ART.format(m.id)}" alt="{esc(m.name)}"></a>
<h2><a href="pokemon/{m.id}.html">{esc(m.name)}</a></h2>
<p class="num">No. {m.id:04d} {self._badge(m)}</p><div class="tags">{tags}</div></article>"""

    def _select(self, name, label, options):
        opts = "".join(f'<option value="{v}">{esc(t)}</option>' for v, t in options)
        return f'<select name="{name}" aria-label="{label}"><option value="">{label}</option>{opts}</select>'

    def _evo_tree(self, mon, current):
        kids = "".join(f'<li><span class="how">{esc(c.method)}</span>{self._evo_tree(c, current)}</li>' for c in mon.evolutions)
        cls = "node current" if mon is current else "node"
        node = f'<a class="{cls}" href="{mon.id}.html"><img loading="lazy" src="{ART.format(mon.id)}" alt="">{esc(mon.name)}</a>'
        return node + (f"<ul>{kids}</ul>" if kids else "")

    # ---------- pages ----------
    def index(self):
        dex = self.__dex
        form = f"""<form class="search" onsubmit="return false">
<input name="q" placeholder="Search name or number" aria-label="Search">
{self._select("type", "All types", [(t, t) for t in dex.chart.types])}
{self._select("gen", "All regions", [(n, f"Gen {n} {r}") for n, r in GENS.items()])}
{self._select("class", "All classes", [(c, c) for c in CLASSES])}</form>"""
        cards = "".join(self._card(m) for m in dex.all())
        return self._page("Browse", f"""{form}<p class="count">{len(dex.all())} Pokémon</p>
<p class="empty" hidden>No Pokémon match. Clear the search or pick other filters.</p>
<section class="grid">{cards}</section>{FILTER_JS}""")

    def detail(self, m):
        dex, root = self.__dex, "../"
        prof = dex.chart.defense_profile(m.types)
        group = lambda test: "".join(self._type_tag(t, root, f" ×{v:g}") for t, v in prof.items() if test(v)) or "<span class='none'>None</span>"
        bars = "".join(f'<div class="stat"><span>{k}</span><b>{v}</b><i style="width:{min(v / 160, 1) * 100:.0f}%"></i></div>'
                       for k, v in m.stats.items())
        top = dex.root(m)
        evo = self._evo_tree(top, m) if top.evolutions else "<p>This Pokémon does not evolve.</p>"
        return self._page(m.name, f"""<section class="hero {m.css_class()}"><img src="{ART.format(m.id)}" alt="{esc(m.name)}">
<div><p class="num">No. {m.id:04d} {self._badge(m)}</p><h1>{esc(m.name)}</h1>
<div class="tags">{''.join(self._type_tag(t, root) for t in m.types)}</div>
<p class="lead">{esc(m.genus)}. {esc(m.summary())}.</p><p class="blurb">{esc(m.flavor)}</p>
<dl><dt>Height</dt><dd>{m.height} m</dd><dt>Weight</dt><dd>{m.weight} kg</dd>
<dt>Class</dt><dd>{m.rarity}</dd><dt>Region</dt><dd>Gen {m.generation}, {GENS[m.generation]}</dd>
<dt>Abilities</dt><dd>{esc(', '.join(m.abilities))}</dd></dl></div></section>
<section class="panel"><h2>Base stats <small>total {m.stats.total}</small></h2>{bars}</section>
<section class="panel"><h2>Type matchups</h2><h3>Weak to</h3><div class="tags">{group(lambda v: v > 1)}</div>
<h3>Resists</h3><div class="tags">{group(lambda v: 0 < v < 1)}</div>
<h3>Immune to</h3><div class="tags">{group(lambda v: v == 0)}</div></section>
<section class="panel"><h2>Evolution</h2><div class="evo">{evo}</div></section>""", root)

    def types(self):
        chart = self.__dex.chart
        ts = chart.types
        head = "".join(f'<th><a class="type t-{t}" href="index.html?type={t}" title="{t}">{t[:3]}</a></th>' for t in ts)
        sym = {2.0: ("x2", "2"), 0.5: ("x05", "½"), 0.0: ("x0", "0"), 1.0: ("x1", "")}
        rows = ""
        for a in ts:
            cells = "".join(f'<td class="{sym[chart.multiplier(a, [d])][0]}">{sym[chart.multiplier(a, [d])][1]}</td>' for d in ts)
            rows += f'<tr><th>{self._type_tag(a, "")}</th>{cells}</tr>'
        return self._page("Type chart", f"""<h1>Type chart</h1><p class="lead">Rows attack, columns defend.
<b>2</b> super effective, <b>½</b> not very effective, <b>0</b> no effect.</p>
<div class="scroll"><table class="chart"><tr><td></td>{head}</tr>{rows}</table></div>""")

    def not_found(self):
        return self._page("Not found", '<p class="empty">That page is not in the Pokédex. Use the Browse link above to find a Pokémon.</p>')

    # ---------- write everything ----------
    def build(self):
        shutil.rmtree(self.__out, ignore_errors=True)
        os.makedirs(os.path.join(self.__out, "pokemon"))
        shutil.copy(os.path.join(HERE, "style.css"), self.__out)
        write = lambda rel, text: open(os.path.join(self.__out, rel), "w", encoding="utf-8").write(text)
        write(".nojekyll", "")  # tell GitHub Pages to serve files as they are
        write("index.html", self.index())
        write("types.html", self.types())
        write("404.html", self.not_found())
        for m in self.__dex.all():
            write(f"pokemon/{m.id}.html", self.detail(m))
        return len(self.__dex.all())


def main():
    dex = Pokedex(load_dataset(), TypeChart(TYPE_RULES))  # downloads on first run, then uses the cache
    n = SiteBuilder(dex).build()
    print(f"Built {n} Pokémon pages into {OUT}\nOpen site/index.html in your browser to preview.")


if __name__ == "__main__":
    main()
