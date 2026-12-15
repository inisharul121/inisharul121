# Hand-Drawn Notebook Artwork Generator

`build.py` renders all custom handwritten SVG sections used in the profile [README](../README.md). Every word is shaped with `uharfbuzz` and converted to vector outlines via `fontTools` so the handwriting renders identically everywhere on GitHub.

## Prerequisites

Install the Python dependencies listed in `requirements.txt` (`fonttools>=4.50` and `uharfbuzz>=0.39`):

```bash
pip install -r art/requirements.txt
```

## Rebuild the SVGs

Run the generator from the repository root:

```bash
python art/build.py
```

- On the first run, `build.py` automatically downloads `Caveat.ttf` and `HomemadeApple.ttf` into `art/fonts/` if they are not already present (`art/fonts/` is git-ignored).
- All generated SVGs are written to `assets/*.svg`.

## Section Map (`art/build.py`)

Edit the text, colors, or layout in the corresponding section function in `art/build.py`, then re-run `python art/build.py`:

| Function | Output file | Purpose |
|---|---|---|
| `header()` | `assets/header.svg` | Greeting, highlighted name, tagline, website link, and coffee mug doodle |
| `now()` | `assets/now.svg` | Sticky-note checklist (`right now`), `things I believe`, and OSS note |
| `process()` | `assets/process.svg` | Five-step build loop (`idea` → `model` → `API` → `data` → `ship`) |
| `stack()` | `assets/stack.svg` | Categorized tech stack with circled daily drivers |
| `projects()` | `assets/projects.svg` | Taped lined index cards (`auth system` and `e-commerce API`) |
| `snake_label()` | `assets/snake-label.svg` | Handwritten header strip above the contribution snake |
| `button(...)` | `assets/btn-*.svg` | Tilted paper link stickers (`website`, `email`, `linkedin`, `x`) |
| `footer()` | `assets/footer.svg` | Closing note, heart doodle, and `HomemadeApple` signature |
