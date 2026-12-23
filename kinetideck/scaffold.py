"""Project scaffolding for ``kd new``: creates a ready-to-edit agent deck project."""
from __future__ import annotations

from pathlib import Path
from typing import Any

STARTER_DECK = r'''r"""{title} — KinetiDeck project.

Edit ``build()`` freely, then run from the kinetideck workspace:

    .venv\Scripts\kd build projects/{slug}/deck.py --review

or directly:

    .venv\Scripts\kd build projects/{slug}/deck.py
"""
from kinetideck import Deck, Theme, path_arc


def build() -> Deck:
    theme = Theme.midnight()
    deck = Deck("{title}", theme=theme)

    # --- Slide 1: animated title -------------------------------------------
    s = deck.add_slide(transition="fade", transition_ms=600, advance_after_ms=3000)
    s.text("{title}", 0.8, 2.0, 11.7, 1.5, size=62, bold=True, font=theme.font_display, name="title")
    s.rect(0.85, 3.62, 3.4, 0.09, fill=theme.accent(0), name="accent")
    s.text("Built with KinetiDeck · edit projects/{slug}/deck.py", 0.8, 4.0, 11.7, 0.6,
           size=20, color=theme.muted, name="subtitle")
    tl = s.animate(auto=True)
    tl.click("title", "fade", duration=500, label="title")
    tl.after_prev("accent", "wipe", direction="right", duration=450, label="accent")
    tl.after_prev("subtitle", "fade", duration=400, ease="out", label="subtitle")
    s.notes("Replace this starter with your own story. Each click() starts a click step; "
            "after_prev()/with_prev() sequence effects inside the step.")

    # --- Slide 2: cards + motion path --------------------------------------
    s2 = deck.add_slide(transition="fade", transition_ms=500)
    s2.text("Three ideas", 0.8, 0.6, 10.0, 0.9, size=40, bold=True, font=theme.font_display, name="heading")
    cards = []
    for i, (title, body) in enumerate([
        ("Clarity", "One message per slide"),
        ("Motion", "Animate to direct attention"),
        ("Sound", "Synchronise cues to the timeline"),
    ]):
        x = 0.8 + i * 4.05
        s2.rect(x, 2.0, 3.7, 3.2, fill=theme.surface, line=theme.accent(i), radius=0.22,
                name=f"card_{{i+1}}")
        s2.text(title, x + 0.35, 2.35, 3.0, 0.6, size=26, bold=True, color=theme.accent(i),
                font=theme.font_display, name=f"cardtitle_{{i+1}}")
        s2.text(body, x + 0.35, 3.05, 3.0, 1.4, size=18, color=theme.muted, name=f"cardbody_{{i+1}}")
        cards.append((f"card_{{i+1}}", f"cardtitle_{{i+1}}", f"cardbody_{{i+1}}"))

    tl2 = s2.animate()
    tl2.click("heading", "fade", duration=400)
    for i, (card, ct, cb) in enumerate(cards):
        tl2.after_prev(card, "fly", direction="bottom", duration=450, ease="out")
        if i == 0:
            tl2.with_prev(ct, "fade", duration=400, delay=150)
            tl2.with_prev(cb, "fade", duration=400, delay=250)
        else:
            tl2.after_prev(ct, "fade", duration=250)
            tl2.after_prev(cb, "fade", duration=250)

    return deck
'''

README_TMPL = """# {title}

KinetiDeck project scaffolded by `kd new`.

- `deck.py` — the deck definition (`build()` returns a `Deck`).
- `out/` — generated `.pptx`, preview video, storyboards (created on build/review).

## Commands (run from the kinetideck workspace root)

```powershell
.\\.venv\\Scripts\\kd build projects/{slug}/deck.py --review
.\\.venv\\Scripts\\kd review projects/{slug}/out/deck.pptx
.\\.venv\\Scripts\\kd validate projects/{slug}/out/deck.pptx
.\\venv\\Scripts\\kd timeline projects/{slug}/out/deck.pptx
```

See `AGENTS.md` in the workspace root for the full authoring workflow and
effect catalogue.
"""


def new_project(name: str, base_dir: str | Path = "projects", title: str | None = None) -> Path:
    slug = "".join(ch if (ch.isalnum() or ch in "-_") else "_" for ch in name.strip()) or "deck"
    title = title or name
    root = Path(base_dir) / slug
    root.mkdir(parents=True, exist_ok=True)
    (root / "out").mkdir(exist_ok=True)
    deck_py = root / "deck.py"
    if deck_py.exists():
        raise FileExistsError(f"{deck_py} already exists")
    deck_py.write_text(STARTER_DECK.format(title=title, slug=slug), encoding="utf-8")
    (root / "README.md").write_text(README_TMPL.format(title=title, slug=slug), encoding="utf-8")
    return root
