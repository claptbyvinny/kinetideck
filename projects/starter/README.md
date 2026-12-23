# Starter Deck

KinetiDeck project scaffolded by `kd new`.

- `deck.py` — the deck definition (`build()` returns a `Deck`).
- `out/` — generated `.pptx`, preview video, storyboards (created on build/review).

## Commands (run from the kinetideck workspace root)

```powershell
.\.venv\Scripts\kd build projects/starter/deck.py --review
.\.venv\Scripts\kd review projects/starter/out/deck.pptx
.\.venv\Scripts\kd validate projects/starter/out/deck.pptx
.\venv\Scripts\kd timeline projects/starter/out/deck.pptx
```

See `AGENTS.md` in the workspace root for the full authoring workflow and
effect catalogue.
