"""Colour themes and typography presets for KinetiDeck decks."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

from .constants import mix


@dataclass
class Theme:
    name: str = "midnight"
    bg: str = "#070B18"
    bg2: str = "#111B36"
    surface: str = "#131D38"
    surface2: str = "#1B2949"
    text: str = "#F4F7FF"
    muted: str = "#93A0BF"
    accents: Sequence[str] = field(default_factory=lambda: ("#5EEAD4", "#FBBF24", "#F472B6", "#818CF8", "#34D399"))
    font: str = "Segoe UI"
    font_display: str = "Bahnschrift"
    font_mono: str = "Cascadia Mono"
    on_accent: str = "#07101F"
    dark: bool = True

    def accent(self, i: int = 0) -> str:
        return self.accents[i % len(self.accents)]

    def dim(self, color: str, amount: float = 0.55) -> str:
        """Blend a colour toward the theme background (for subtler fills)."""
        return mix(color, self.bg, amount)

    def lift(self, color: str, amount: float = 0.15) -> str:
        return mix(color, "#FFFFFF", amount)

    @classmethod
    def midnight(cls) -> "Theme":
        return cls()

    @classmethod
    def aurora(cls) -> "Theme":
        return cls(
            name="aurora",
            bg="#0B0A1F", bg2="#1B1040", surface="#191538", surface2="#241D52",
            text="#F5F3FF", muted="#A5A0C8",
            accents=("#A78BFA", "#22D3EE", "#F472B6", "#FDE047", "#4ADE80"),
            font="Segoe UI", font_display="Bahnschrift", dark=True,
        )

    @classmethod
    def paper(cls) -> "Theme":
        return cls(
            name="paper",
            bg="#F7F4EE", bg2="#EDE6DA", surface="#FFFFFF", surface2="#F1ECE3",
            text="#1B1A17", muted="#6B665C",
            accents=("#E4572E", "#2E86AB", "#2A9D8F", "#7B2CBF", "#F2B134"),
            font="Segoe UI", font_display="Georgia", font_mono="Consolas",
            on_accent="#FFFFFF", dark=False,
        )

    @classmethod
    def blueprint(cls) -> "Theme":
        return cls(
            name="blueprint",
            bg="#0A192F", bg2="#112240", surface="#112240", surface2="#1D2D50",
            text="#E6F1FF", muted="#8892B0",
            accents=("#64FFDA", "#FFD166", "#FF6B6B", "#CCD6F6", "#7AA2F7"),
            font="Segoe UI", font_display="Bahnschrift", dark=True,
        )
