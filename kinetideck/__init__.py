"""KinetiDeck — an animation-first PowerPoint workspace for AI agents."""
from .anim import (EffectSpec, Timeline, TriggerTimeline, make_effect, path_arc, path_circle,
                   path_cubic, path_loop, path_polyline)
from .deck import Deck, ShapeRef, SlideBuilder
from .theme import Theme
from .timing import MediaNode

__version__ = "0.2.0"
__all__ = [
    "Deck", "SlideBuilder", "ShapeRef", "Theme", "Timeline", "TriggerTimeline", "EffectSpec",
    "MediaNode", "make_effect", "path_arc", "path_circle", "path_cubic", "path_loop", "path_polyline",
]
