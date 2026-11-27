# Pokédex

Browse every Pokémon: types, stats, evolutions and type matchups.
Python generates the website, HTML and CSS display it, and GitHub Pages hosts it.

## Preview on your computer
    python build.py        # first run downloads all Pokémon from PokeAPI (needs internet)
    # then open site/index.html in your browser

## Deploy on GitHub
1. Create a new GitHub repository and upload every file in this folder, including the `.github` folder.
2. In the repository go to **Settings → Pages** and set **Source** to **GitHub Actions**.
3. Push to `main` (or open the **Actions** tab and run **Deploy Pokédex to GitHub Pages**).
4. After the run finishes (the first one takes a few minutes), your site is at
   `https://<your-username>.github.io/<repository-name>/`.

## Files
- `build.py` generates the static site (the "backend")
- `models.py` OOP classes: abstraction, encapsulation, inheritance, polymorphism
- `pokeapi.py` downloads and caches the Pokémon data
- `data.py` type effectiveness rules
- `style.css` styling
