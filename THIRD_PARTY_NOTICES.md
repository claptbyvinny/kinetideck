# Third-party notices and licences

KinetiDeck's own code and documentation are licensed under the MIT License
(see `LICENSE`). This file records third-party material that is either
depended on or shipped in this repository.

## 1. Runtime dependencies (not vendored in this repository)

Installed via `pip` from `pyproject.toml` / `requirements.txt`; each retains
its own licence:

| Package | Purpose | Licence |
|---|---|---|
| `python-pptx` | OOXML presentation generation | MIT |
| `Pillow` | image processing / software renderer | MIT-CMU (HPND) |
| `numpy` | numeric rendering, audio synthesis | BSD-3-Clause |
| `imageio-ffmpeg` | ships an ffmpeg binary used for encoding/decoding | BSD-2-Clause (package); bundled ffmpeg under its own LGPL/GPL terms |
| `pywin32` (Windows only) | PowerPoint COM automation | PSF-style |
| `pytest` (dev) | tests | MIT |

Reference XML in `reference/powerpoint_ground_truth/` was generated locally
with Microsoft PowerPoint 16 for interoperability verification. Microsoft and
PowerPoint are trademarks of Microsoft Corporation; this project is not
affiliated with or endorsed by Microsoft.

The verified filter/preset vocabulary and dead-path list were informed by
[BramAlkema/pptx-animation-skill](https://github.com/BramAlkema/pptx-animation-skill)
(MIT).

## 2. Example source images (`examples/assets/`)

These images are **source material for the example decks**, not part of the
KinetiDeck library. Each example script builds derivative, colour-graded and
framed images locally; the derived decks credit the sources in their slides
and speaker notes. If you reuse an image, keep its attribution and licence.

### 2.1 Fighters (`examples/assets/fighters/photos_raw/`)

Source: Wikimedia Commons. Credits, licence URLs and Commons page links for
every file are in `PHOTO_CREDITS` in `examples/02_fighters.py`.

- **Public domain (U.S. Government / DoD):** `f22_1`, `f22_17`, `f22_5`,
  `f35_0`, `f35_4`, `f35_6`, `f35_7`, `f35_12`, `f35_19`.
- **CC BY 2.0** (<https://creativecommons.org/licenses/by/2.0/>): `f22_10`
  (wallycacsabre), `f22_7` (U.S. Pacific Air Forces), `tpy_14` (Ronnie
  Macdonald), `tpy_1` (wallycacsabre), `tpy_11` (GerardvdSchaaf), `tpy_13`
  (Ronnie Macdonald).
- **CC BY 4.0** (<https://creativecommons.org/licenses/by/4.0/>): `tpy_0`
  and `tpy_19` (Julian Herzog).

### 2.2 Napoleon (`examples/assets/napoleon/raw/`)

All files are faithful reproductions of public-domain paintings or prints
from Wikimedia Commons except one:

- `code.jpg` — photograph of *Code civil des Français* (Historical Museum of
  the Palatinate, Speyer) by **DerHexer**, licensed **CC BY-SA 4.0**
  (<https://creativecommons.org/licenses/by-sa/4.0/>). The raw photograph is
  redistributed unmodified here; the deck crops, colour-grades and frames it.
  Credit is shown on slide 7 and slide 18 and in speaker notes.

Full title/author/year records are in `CREDITS` in `examples/napoleon_art.py`.

### 2.3 Vietnam (`examples/assets/vietnam/raw/`)

Source: Wikimedia Commons. Per-file title, author, licence, date, description
and page link are in `examples/assets/vietnam/credits.json`.

- **Public domain (U.S. Government / service-branch photographs, except where
  noted):** all 32 photographs other than the two memorial images listed
  below. This includes the PAVN photograph of Dien Bien Phu and the 1946 Ho Chi
  Minh portrait, both marked public domain on Wikimedia Commons.
- **CC0 1.0:** `memorial_reflection.jpg` — Vietnam Veterans Memorial
  reflection, 2009, by **Gary Todd** (CC0).
- **CC BY 2.5** (<https://creativecommons.org/licenses/by/2.5/>):
  `memorial_veteran.jpg` — “A Marine at Vietnam Memorial”, 2002, by **Meutia
  Chaerani – Indradi Soemardjan**. Attribution is given on slide 13, slide 14
  and in speaker notes; no endorsement is implied. The raw photograph is
  redistributed unmodified; the deck crops, converts to duotone and frames it.

### 2.4 Fonts

No font files are distributed. Example decks request Windows system fonts
(Georgia, Segoe UI, Bahnschrift, Cascadia Mono, Arial Narrow, Courier New,
Bookman Old Style). Other systems substitute fallback fonts.
