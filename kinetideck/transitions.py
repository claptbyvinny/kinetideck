"""Slide transition XML (Morph, Fade, Push, Wipe, Cover, Split, Zoom...).

Verified against PowerPoint 16 output (see reference/powerpoint_ground_truth):

* Morph uses Office 2019+ ``p159:morph`` inside an ``mc:AlternateContent``
  with a ``p:fade`` fallback and ``p14:dur`` for duration.
* Fade uses ``p:fade thruBlk="1"`` and is wrapped so ``p14:dur`` gives exact
  millisecond control.
* ``advTm`` on ``p:transition`` enables auto-advance after N milliseconds.
"""
from __future__ import annotations

from xml.sax.saxutils import escape

NS_MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
NS_P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
NS_P159 = "http://schemas.microsoft.com/office/powerpoint/2015/09/main"


def transition_xml(name: str = "fade", duration_ms: int | None = 700,
                   advance_ms: int | None = None, direction: str | None = None) -> str:
    """Return the XML fragment for a slide transition (or '' for none).

    Parameters
    ----------
    name:
        ``morph``, ``fade``, ``push``, ``wipe``, ``cover``, ``zoom``, ``none``.
    duration_ms:
        Transition duration in milliseconds (PowerPoint 2010+ ``p14:dur``).
    advance_ms:
        If set, slide advances automatically this many ms after it appears
        (``advTm``).  Ignored for a pure on-click transition when ``None``.
    direction:
        Direction for push/wipe/cover: ``left``/``right``/``up``/``down``.
    """
    n = (name or "none").strip().lower().replace("-", "_")
    if n in ("none", ""):
        if advance_ms is None:
            return ""
        return f'<p:transition advTm="{int(advance_ms)}"/>'

    adv = f' advTm="{int(advance_ms)}"' if advance_ms is not None else ""
    dir_map = {"left": "l", "right": "r", "up": "u", "down": "d"}
    d = dir_map.get(str(direction).lower()) if direction else None

    if n in ("morph", "morph_by_object", "morph_by_word", "morph_by_char"):
        option = {"morph": "byObject", "morph_by_object": "byObject",
                  "morph_by_word": "byWord", "morph_by_char": "byChar"}.get(n, "byObject")
        dur = int(duration_ms if duration_ms is not None else 1000)
        return (
            f'<mc:AlternateContent xmlns:mc="{NS_MC}">'
            f'<mc:Choice xmlns:p159="{NS_P159}" Requires="p159">'
            f'<p:transition spd="slow" xmlns:p14="{NS_P14}" p14:dur="{dur}"{adv}>'
            f'<p159:morph option="{option}"/></p:transition></mc:Choice>'
            f'<mc:Fallback><p:transition spd="slow"{adv}><p:fade/></p:transition></mc:Fallback>'
            f'</mc:AlternateContent>'
        )

    dir_attr = f' dir="{d}"' if d else ""
    effects: dict[str, str] = {
        "fade": '<p:fade thruBlk="1"/>',
        "push": f"<p:push{dir_attr}/>",
        "wipe": f"<p:wipe{dir_attr}/>",
        "cover": f"<p:cover{dir_attr}/>",
        "zoom": "<p:zoom/>",
        "split": f"<p:split{(' orient=\"' + d + '\"') if d else ''}/>",
        "dissolve": "<p:dissolve/>",
        "cut": "<p:cut/>",
    }
    if n not in effects:
        raise ValueError(f"Unknown transition {name!r}; use one of {sorted(effects) + ['morph', 'none']}")
    inner = effects[n]
    dur = int(duration_ms) if duration_ms is not None else 700
    # Wrap in AlternateContent so p14:dur is ignored gracefully by old readers.
    # PowerPoint itself emits this wrapper for fade; other transitions accept it too.
    return (
        f'<mc:AlternateContent xmlns:mc="{NS_MC}">'
        f'<mc:Choice xmlns:p14="{NS_P14}" Requires="p14">'
        f'<p:transition spd="slow" p14:dur="{dur}"{adv}>{inner}</p:transition></mc:Choice>'
        f'<mc:Fallback><p:transition spd="slow"{adv}>{inner}</p:transition></mc:Fallback>'
        f'</mc:AlternateContent>'
    )
