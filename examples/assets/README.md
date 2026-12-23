# Example source images

These folders hold the unmodified source images used by the example decks so
that `kd build examples/<script>.py` works offline from a fresh clone.

```
assets/
├─ fighters/photos_raw/   17 aircraft photos (Wikimedia Commons; PD + CC BY)
├─ napoleon/raw/          25 artworks/stills (public-domain paintings + 1 CC BY-SA 4.0 photo)
└─ vietnam/
   ├─ raw/                34 archival photographs (Wikimedia Commons; PD + CC0 + 1 CC BY 2.5)
   └─ credits.json        per-file title, author, licence, description and source URL
```

Derived assets (graded/framed images, backgrounds, videos, soundtracks, decks)
are generated locally into `out/` and are git-ignored. Full attributions and
licence details are in [`../../THIRD_PARTY_NOTICES.md`](../../THIRD_PARTY_NOTICES.md)
and in the example scripts.
