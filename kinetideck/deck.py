"""High-level deck / slide / shape builders for KinetiDeck.

Everything here is built on python-pptx plus raw OOXML for the things
python-pptx does not expose (gradients, alpha fills, glows, transitions,
timing trees, audio embedding).
"""
from __future__ import annotations

import copy
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

from .anim import Timeline
from .constants import (A_NS, EMU_PER_INCH, NS, P_NS, R_NS, SLIDE_H_EMU, SLIDE_H_IN,
                        SLIDE_W_EMU, SLIDE_W_IN, norm_hex)
from .media import _transparent_png, extract_poster, media_duration_ms, patch_audio_in_pptx
from .theme import Theme
from .timing import MediaNode, compile_timing
from .transitions import transition_xml

_ALIGN = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT, "justify": PP_ALIGN.JUSTIFY}
_ANCHOR = {"top": MSO_ANCHOR.TOP, "middle": MSO_ANCHOR.MIDDLE, "center": MSO_ANCHOR.MIDDLE, "bottom": MSO_ANCHOR.BOTTOM}
_MC_NS = NS["mc"]


def _in(v: float) -> Emu:
    return Emu(int(round(v * EMU_PER_INCH)))


def _frag(xml: str) -> Any:
    """Parse an XML fragment with the presentation namespaces declared."""
    wrapper = (
        f'<root xmlns:p="{NS["p"]}" xmlns:a="{NS["a"]}" xmlns:r="{NS["r"]}" xmlns:mc="{NS["mc"]}" '
        f'xmlns:p14="{NS["p14"]}" xmlns:p159="{NS["p159"]}">{xml}</root>'
    )
    root = etree.fromstring(wrapper.encode("utf-8"))
    return root[0]


def _solid_fill_el(color: str, alpha: float = 1.0) -> Any:
    c = norm_hex(color)
    xml = f'<a:solidFill><a:srgbClr val="{c}">'
    if alpha < 0.999:
        xml += f'<a:alpha val="{int(round(max(0.0, alpha) * 100000))}"/>'
    xml += "</a:srgbClr></a:solidFill>"
    return _frag(xml)


def _remove_fill(spPr: Any) -> None:
    for tag in ("a:noFill", "a:solidFill", "a:gradFill", "a:blipFill", "a:pattFill", "a:grpFill"):
        for el in spPr.findall(qn(tag)):
            spPr.remove(el)


def _insert_fill(spPr: Any, el: Any) -> None:
    _remove_fill(spPr)
    stop_tags = {qn("a:ln"), qn("a:effectLst"), qn("a:effectDag"), qn("a:scene3d"), qn("a:sp3d"), qn("a:extLst")}
    idx = len(spPr)
    for i, child in enumerate(spPr):
        if child.tag in stop_tags:
            idx = i
            break
    spPr.insert(idx, el)


def _set_shape_fill(shape: Any, fill: str | None = "#FFFFFF", alpha: float = 1.0,
                    gradient: Sequence[tuple[float, str]] | None = None, angle: float = 135.0) -> None:
    spPr = shape._element.spPr
    if gradient is not None:
        stops = "".join(
            f'<a:gs pos="{int(round(pos * 100000))}"><a:srgbClr val="{norm_hex(col)}">'
            + (f'<a:alpha val="{int(round(alpha * 100000))}"/>' if alpha < 0.999 else "")
            + "</a:srgbClr></a:gs>" for pos, col in gradient
        )
        el = _frag(f'<a:gradFill rotWithShape="1"><a:gsLst>{stops}</a:gsLst>'
                   f'<a:lin ang="{int(round(angle * 60000))}" scaled="0"/></a:gradFill>')
        _insert_fill(spPr, el)
    elif fill is None:
        _insert_fill(spPr, _frag("<a:noFill/>"))
    else:
        _insert_fill(spPr, _solid_fill_el(fill, alpha))


def _set_line(shape: Any, color: str | None = None, width: float = 1.0, alpha: float = 1.0,
              dash: str | None = None, arrow_end: bool = False, arrow_start: bool = False) -> None:
    ln = shape.line
    if color is None:
        ln.fill.background()
        return
    spPr = shape._element.spPr
    for el in spPr.findall(qn("a:ln")):
        spPr.remove(el)
    c = norm_hex(color)
    w_emu = int(round(width * 12700))
    xml = f'<a:ln w="{w_emu}"><a:solidFill><a:srgbClr val="{c}">'
    if alpha < 0.999:
        xml += f'<a:alpha val="{int(round(alpha * 100000))}"/>'
    xml += "</a:srgbClr></a:solidFill>"
    if dash:
        dash_map = {"dash": "dash", "dot": "sysDot", "round": "sysDot", "long": "lgDash", "square": "sysDash"}
        xml += f'<a:prstDash val="{dash_map.get(dash, dash)}"/>'
    xml += '<a:round/>'
    if arrow_start:
        xml += '<a:headEnd type="triangle" w="med" len="med"/>'
    if arrow_end:
        xml += '<a:tailEnd type="triangle" w="med" len="med"/>'
    xml += "</a:ln>"
    new_ln = _frag(xml)
    # ln goes after fill, before effectLst/scene3d/extLst
    stop_tags = {qn("a:effectLst"), qn("a:effectDag"), qn("a:scene3d"), qn("a:sp3d"), qn("a:extLst")}
    idx = len(spPr)
    for i, child in enumerate(spPr):
        if child.tag in stop_tags:
            idx = i
            break
    spPr.insert(idx, new_ln)


def _set_effects(shape: Any, shadow: dict[str, Any] | bool | None = None,
                 glow: dict[str, Any] | None = None) -> None:
    spPr = shape._element.spPr
    for el in spPr.findall(qn("a:effectLst")):
        spPr.remove(el)
    if not shadow and not glow:
        # ensure no inherited theme shadow
        spPr.append(_frag("<a:effectLst/>"))
        return
    inner = ""
    if isinstance(shadow, dict):
        blur = float(shadow.get("blur", 16))
        dist = float(shadow.get("dist", 6))
        direction = float(shadow.get("dir", 90))
        alpha = float(shadow.get("alpha", 0.35))
        col = shadow.get("color", "#000000")
        inner += (
            f'<a:outerShdw blurRad="{int(round(blur * 12700))}" dist="{int(round(dist * 12700))}" '
            f'dir="{int(round(direction * 60000))}" algn="ctr" rotWithShape="0">'
            f'<a:srgbClr val="{norm_hex(col)}"><a:alpha val="{int(round(alpha * 100000))}"/></a:srgbClr></a:outerShdw>'
        )
    if glow:
        rad = float(glow.get("radius", 10))
        alpha = float(glow.get("alpha", 0.55))
        inner += (
            f'<a:glow rad="{int(round(rad * 12700))}"><a:srgbClr val="{norm_hex(glow.get("color", "#FFFFFF"))}">'
            f'<a:alpha val="{int(round(alpha * 100000))}"/></a:srgbClr></a:glow>'
        )
    el = _frag(f"<a:effectLst>{inner}</a:effectLst>")
    # effectLst goes after ln (or fill/geom) and before scene3d/extLst
    stop_tags = {qn("a:scene3d"), qn("a:sp3d"), qn("a:extLst")}
    idx = len(spPr)
    for i, child in enumerate(spPr):
        if child.tag in stop_tags:
            idx = i
            break
    spPr.insert(idx, el)


def _write_text_frame(tf: Any, text: str | Sequence[str], *, size: float = 24, color: str = "#FFFFFF",
                      font: str = "Segoe UI", bold: bool = False, italic: bool = False,
                      align: str = "left", valign: str = "top", line_spacing: float | None = None,
                      space_after: float = 0, char_spacing: float = 0,
                      margins: tuple[float, float, float, float] = (0, 0, 0, 0),
                      wrap: bool = True) -> None:
    tf.word_wrap = wrap
    try:
        tf.auto_size = MSO_AUTO_SIZE.NONE
    except Exception:
        pass
    tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = (_in(m) for m in margins)
    tf.vertical_anchor = _ANCHOR.get(str(valign).lower(), MSO_ANCHOR.TOP)
    if isinstance(text, str):
        paragraphs = text.split("\n")
    else:
        paragraphs = [str(p) for p in text]
    tf.clear()
    for i, para_text in enumerate(paragraphs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = _ALIGN.get(str(align).lower(), PP_ALIGN.LEFT)
        if line_spacing is not None:
            p.line_spacing = line_spacing
        if space_after:
            p.space_after = Pt(space_after)
        run = p.add_run()
        run.text = para_text
        f = run.font
        f.size = Pt(size)
        f.bold = bool(bold)
        f.italic = bool(italic)
        f.name = font
        f.color.rgb = RGBColor.from_string(norm_hex(color))
        if char_spacing:
            rPr = run._r.get_or_add_rPr()
            rPr.set("spc", str(int(round(char_spacing * 100))))


class ShapeRef:
    """Reference to a shape on a slide (usable as an animation target)."""

    def __init__(self, slide: "SlideBuilder", shape: Any, name: str, kind: str):
        self.slide = slide
        self.shape = shape
        self.name = name
        self.kind = kind

    @property
    def shape_id(self) -> int:
        return int(self.shape.shape_id)

    @property
    def element(self) -> Any:
        return self.shape._element

    def set_text(self, text: str | Sequence[str], **kw: Any) -> "ShapeRef":
        _write_text_frame(self.shape.text_frame, text, font=kw.pop("font", self.slide.deck.theme.font), **kw)
        return self

    def __repr__(self) -> str:  # pragma: no cover
        return f"<ShapeRef {self.name!r} id={self.shape_id} kind={self.kind}>"


class SlideBuilder:
    """Fluent builder for a single slide."""

    def __init__(self, deck: "Deck", slide: Any, index: int):
        self.deck = deck
        self.slide = slide
        self.index = index
        self.theme = deck.theme
        self._shapes: dict[str, ShapeRef] = {}
        self._shapes_by_id: dict[int, ShapeRef] = {}
        self._timeline: Timeline | None = None
        self._media: list[MediaNode] = []
        self._audio_names: list[str] = []
        self._transition: dict[str, Any] | None = None
        self._notes: str | None = None
        self._bg_applied = False

    # ------------------------------------------------------------ internals
    def _register(self, shape: Any, name: str | None, kind: str) -> ShapeRef:
        if name is None:
            i = len(self._shapes) + 1
            name = f"{kind}_{i}"
            while name in self._shapes:
                i += 1
                name = f"{kind}_{i}"
        if name in self._shapes:
            raise ValueError(f"Shape name {name!r} already used on this slide; names must be unique")
        shape.name = name
        ref = ShapeRef(self, shape, name, kind)
        self._shapes[name] = ref
        self._shapes_by_id[ref.shape_id] = ref
        return ref

    def _paragraph_range(self, shape_id: int, opts: dict[str, Any] | None = None) -> tuple[int, int]:
        """Resolve the ``p:pRg st/end`` range for text-targeting effects.

        Default = every paragraph in the shape (0 .. count-1, inclusive, which
        is how PowerPoint indexes ``p:pRg``).  Override per effect with
        ``paragraph=N``, ``paragraph_end=N`` or ``paragraph_range=(st, end)``.
        """
        opts = opts or {}
        count = 1
        ref = self._shapes_by_id.get(int(shape_id))
        if ref is not None:
            try:
                sh = ref.shape
                if getattr(sh, "has_text_frame", False):
                    count = max(1, len(sh.text_frame.paragraphs))
            except Exception:
                count = 1
        if "paragraph_range" in opts:
            st, en = (int(x) for x in opts["paragraph_range"])
        elif "paragraph" in opts:
            st = en = int(opts["paragraph"])
        elif "paragraph_end" in opts:
            st, en = 0, int(opts["paragraph_end"])
        else:
            st, en = 0, count - 1
        st = max(0, min(st, count - 1))
        en = max(st, min(en, count - 1))
        return st, en

    def _resolve_target(self, target: Any) -> tuple[int, str]:
        if isinstance(target, ShapeRef):
            return target.shape_id, target.name
        if isinstance(target, str):
            if target in self._shapes:
                r = self._shapes[target]
                return r.shape_id, r.name
            raise KeyError(f"No shape named {target!r} on slide {self.index}; available: {sorted(self._shapes)}")
        if hasattr(target, "shape_id"):
            return int(target.shape_id), str(target.name)
        if isinstance(target, int):
            for r in self._shapes.values():
                if r.shape_id == target:
                    return r.shape_id, r.name
            raise KeyError(f"No shape with id {target} on slide {self.index}")
        raise TypeError(f"Cannot resolve animation target {target!r}")

    # -------------------------------------------------------------- drawing
    def background(self, color: str | None = None,
                   gradient: Sequence[tuple[float, str]] | None = None,
                   angle: float = 135.0) -> "SlideBuilder":
        """Set the slide background to a solid colour or gradient."""
        if gradient is None:
            if color is None:
                color = self.theme.bg
            gradient = [(0.0, color), (1.0, color)]
        cSld = self.slide._element.cSld
        for bg in cSld.findall(qn("p:bg")):
            cSld.remove(bg)
        stops = "".join(f'<a:gs pos="{int(round(p * 100000))}"><a:srgbClr val="{norm_hex(c)}"/></a:gs>' for p, c in gradient)
        bg_el = _frag(
            f'<p:bg><p:bgPr><a:gradFill rotWithShape="1"><a:gsLst>{stops}</a:gsLst>'
            f'<a:lin ang="{int(round(angle * 60000))}" scaled="0"/></a:gradFill><a:effectLst/></p:bgPr></p:bg>'
        )
        cSld.insert(0, bg_el)
        self._bg_applied = True
        return self

    def text(self, text: str | Sequence[str], x: float, y: float, w: float, h: float, *,
             size: float = 24, color: str | None = None, font: str | None = None,
             bold: bool = False, italic: bool = False, align: str = "left", valign: str = "top",
             line_spacing: float | None = None, space_after: float = 0, char_spacing: float = 0,
             margins: tuple[float, float, float, float] = (0, 0, 0, 0),
             name: str | None = None, fill: str | None = None, alpha: float = 1.0,
             line: str | None = None, line_width: float = 1.0, radius: float | None = None,
             shadow: dict[str, Any] | bool | None = None, glow: dict[str, Any] | None = None,
             rotation: float = 0.0) -> ShapeRef:
        """Add a text box (or styled rounded/rectangular text card with ``fill``)."""
        if fill is not None or line is not None or radius is not None:
            shp_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
            shape = self.slide.shapes.add_shape(shp_type, _in(x), _in(y), _in(w), _in(h))
            if radius and shp_type == MSO_SHAPE.ROUNDED_RECTANGLE:
                shape.adjustments[0] = min(0.5, float(radius) / max(0.01, min(w, h)))
            _set_shape_fill(shape, fill, alpha)
            _set_line(shape, line, line_width)
            _set_effects(shape, shadow, glow)
        else:
            shape = self.slide.shapes.add_textbox(_in(x), _in(y), _in(w), _in(h))
            _set_shape_fill(shape, None)
            _set_line(shape, None)
        if rotation:
            shape.rotation = rotation
        _write_text_frame(
            shape.text_frame, text, size=size, color=color or self.theme.text,
            font=font or self.theme.font, bold=bold, italic=italic, align=align, valign=valign,
            line_spacing=line_spacing, space_after=space_after, char_spacing=char_spacing, margins=margins,
        )
        return self._register(shape, name, "text")

    def rect(self, x: float, y: float, w: float, h: float, *, fill: str | None = None, alpha: float = 1.0,
             gradient: Sequence[tuple[float, str]] | None = None, grad_angle: float = 135.0,
             line: str | None = None, line_width: float = 1.0, line_alpha: float = 1.0, radius: float = 0.0,
             dash: str | None = None, shadow: dict[str, Any] | bool | None = None,
             glow: dict[str, Any] | None = None, rotation: float = 0.0,
             text: str | Sequence[str] | None = None, size: float = 18, color: str | None = None,
             font: str | None = None, bold: bool = False, align: str = "center", valign: str = "middle",
             margins: tuple[float, float, float, float] = (0.08, 0.04, 0.08, 0.04),
             name: str | None = None) -> ShapeRef:
        """Add a rectangle / rounded rectangle / pill card."""
        if radius and radius > 0:
            shape = self.slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, _in(x), _in(y), _in(w), _in(h))
            shape.adjustments[0] = min(0.5, float(radius) / max(0.01, min(w, h)))
        else:
            shape = self.slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, _in(x), _in(y), _in(w), _in(h))
        _set_shape_fill(shape, fill, alpha, gradient=gradient, angle=grad_angle)
        _set_line(shape, line, line_width, line_alpha, dash=dash)
        _set_effects(shape, shadow, glow)
        if rotation:
            shape.rotation = rotation
        if text is not None:
            _write_text_frame(shape.text_frame, text, size=size, color=color or self.theme.text,
                              font=font or self.theme.font, bold=bold, align=align, valign=valign, margins=margins)
        return self._register(shape, name, "rect")

    def pill(self, x: float, y: float, w: float, h: float, **kw: Any) -> ShapeRef:
        """Rounded pill shape (corner radius = half height)."""
        kw.setdefault("radius", h / 2.0)
        return self.rect(x, y, w, h, **kw)

    def ellipse(self, x: float, y: float, w: float, h: float, **kw: Any) -> ShapeRef:
        """Add an ellipse/circle."""
        shape = self.slide.shapes.add_shape(MSO_SHAPE.OVAL, _in(x), _in(y), _in(w), _in(h))
        _set_shape_fill(shape, kw.get("fill"), kw.get("alpha", 1.0), gradient=kw.get("gradient"),
                        angle=kw.get("grad_angle", 135.0))
        _set_line(shape, kw.get("line"), kw.get("line_width", 1.0), kw.get("line_alpha", 1.0), dash=kw.get("dash"))
        _set_effects(shape, kw.get("shadow"), kw.get("glow"))
        if kw.get("rotation"):
            shape.rotation = kw["rotation"]
        if kw.get("text") is not None:
            _write_text_frame(shape.text_frame, kw["text"], size=kw.get("size", 18),
                              color=kw.get("color") or self.theme.text, font=kw.get("font") or self.theme.font,
                              bold=kw.get("bold", False), align=kw.get("align", "center"), valign="middle",
                              margins=kw.get("margins", (0.04, 0.02, 0.04, 0.02)))
        return self._register(shape, kw.get("name"), "ellipse")

    circle = ellipse

    def arrow(self, x: float, y: float, w: float, h: float, *, direction: str = "right", **kw: Any) -> ShapeRef:
        """Add a block arrow (right/left/up/down) that can be animated as one shape."""
        m = {"right": MSO_SHAPE.RIGHT_ARROW, "left": MSO_SHAPE.LEFT_ARROW,
             "up": MSO_SHAPE.UP_ARROW, "down": MSO_SHAPE.DOWN_ARROW}
        if direction not in m:
            raise ValueError("direction must be right/left/up/down")
        shape = self.slide.shapes.add_shape(m[direction], _in(x), _in(y), _in(w), _in(h))
        _set_shape_fill(shape, kw.get("fill", self.theme.accent(0)), kw.get("alpha", 1.0),
                        gradient=kw.get("gradient"))
        _set_line(shape, kw.get("line"), kw.get("line_width", 1.0))
        _set_effects(shape, kw.get("shadow"), kw.get("glow"))
        return self._register(shape, kw.get("name"), "arrow")

    def line(self, x1: float, y1: float, x2: float, y2: float, *, color: str | None = None,
             width: float = 2.0, alpha: float = 1.0, dash: str | None = None, arrow: bool = False,
             arrow_start: bool = False, name: str | None = None) -> ShapeRef:
        """Straight connector line (optionally with arrowhead)."""
        conn = self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, _in(x1), _in(y1), _in(x2), _in(y2))
        _set_line(conn, color or self.theme.accent(0), width, alpha, dash=dash, arrow_end=arrow, arrow_start=arrow_start)
        _set_effects(conn, None, None)
        return self._register(conn, name, "line")

    def image(self, path: str | os.PathLike, x: float, y: float, w: float | None = None,
              h: float | None = None, *, name: str | None = None, shadow: dict[str, Any] | bool | None = None,
              border_radius: float | None = None) -> ShapeRef:
        """Add a picture (PNG/JPG/GIF).  Animated GIFs keep animating in slideshow."""
        kw: dict[str, Any] = {}
        if w is not None:
            kw["width"] = _in(w)
        if h is not None:
            kw["height"] = _in(h)
        pic = self.slide.shapes.add_picture(str(path), _in(x), _in(y), **kw)
        if shadow:
            _set_effects(pic, shadow, None)
        ref = self._register(pic, name, "image")
        if border_radius:
            spPr = pic._element.spPr
            geom = spPr.find(qn("a:prstGeom"))
            if geom is not None:
                geom.set("prst", "roundRect")
                av = geom.find(qn("a:avLst"))
                if av is None:
                    av = etree.SubElement(geom, qn("a:avLst"))
                for ch in list(av):
                    av.remove(ch)
                gd = etree.SubElement(av, qn("a:gd"))
                gd.set("name", "adj")
                gd.set("fmla", f"val {int(50000 * min(1.0, border_radius * 2 / max(0.01, min(ref.shape.width / EMU_PER_INCH, ref.shape.height / EMU_PER_INCH))))}")
        return ref

    # --------------------------------------------------------------- media
    def _add_audio_media(self, path: Path, *, poster: str | None, x: float, y: float, w: float, h: float,
                         autoplay: bool, volume: float, start_ms: int, loop: bool, name: str | None,
                         link: str | None = None, link_delay_ms: int = 0) -> ShapeRef:
        mime = {".wav": "audio/x-wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4"}.get(path.suffix.lower(), "audio/x-wav")
        movie = self.slide.shapes.add_movie(str(path), _in(x), _in(y), _in(w), _in(h),
                                            poster_frame_image=poster, mime_type=mime)
        ref = self._register(movie, name, "audio")
        self._audio_names.append(ref.name)
        self._media.append(MediaNode(
            kind="audio", shape_id=ref.shape_id, start_ms=int(start_ms), duration_ms=media_duration_ms(path),
            volume=volume, autoplay=autoplay, loop=loop, link=link, link_delay_ms=int(link_delay_ms),
        ))
        return ref

    def video(self, path: str | os.PathLike, x: float, y: float, w: float, h: float, *,
              autoplay: bool = True, loop: bool = False, volume: float = 0.8,
              start_ms: int = 0, poster: str | os.PathLike | None = None,
              poster_at: float = 0.0, name: str | None = None) -> ShapeRef:
        """Embed an MP4 (H.264/yuv420p recommended) as autoplay or click-to-play.

        ``autoplay=False`` adds an interactive sequence on the video shape so the
        first click starts playback (poster visible until then).
        """
        path = Path(path)
        poster_file = str(poster) if poster is not None else extract_poster(path, at=poster_at)
        movie = self.slide.shapes.add_movie(str(path), _in(x), _in(y), _in(w), _in(h),
                                            poster_frame_image=poster_file, mime_type="video/mp4")
        ref = self._register(movie, name, "video")
        self._media.append(MediaNode(kind="video", shape_id=ref.shape_id, start_ms=int(start_ms),
                                     duration_ms=media_duration_ms(path), volume=volume,
                                     autoplay=bool(autoplay), loop=loop))
        return ref

    def audio(self, path: str | os.PathLike, *, autoplay: bool = True, volume: float = 0.8,
              start_ms: int = 0, loop: bool = False, name: str | None = None,
              x: float | None = None, y: float | None = None, w: float | None = None,
              h: float | None = None, poster: str | os.PathLike | None = None) -> ShapeRef:
        """Embed audio (WAV/MP3) as autoplay (invisible) or click-to-play (speaker icon).

        Autoplay audio uses a transparent 1x1 PNG poster (never ``hidden="1"``,
        which mutes media in PowerPoint's exported video) and a tiny corner
        footprint.  Click-to-play audio defaults to the standard speaker icon
        and is triggered by clicking that icon in slideshow.
        """
        path = Path(path)
        if autoplay:
            poster_file = str(poster) if poster is not None else _transparent_png()
            x = 0.08 if x is None else x
            y = 0.08 if y is None else y
            w = 0.06 if w is None else w
            h = 0.06 if h is None else h
        else:
            poster_file = str(poster) if poster is not None else None
            x = 0.25 if x is None else x
            y = 0.25 if y is None else y
            w = 0.45 if w is None else w
            h = 0.45 if h is None else h
        return self._add_audio_media(path, poster=poster_file, x=x, y=y, w=w, h=h, autoplay=bool(autoplay),
                                     volume=volume, start_ms=start_ms, loop=loop, name=name)

    def sfx(self, label: str, sound: str | None = None, *, path: str | os.PathLike | None = None,
            params: dict[str, Any] | None = None, gain: float = 1.0, delay_ms: int = 0,
            volume: float = 0.9, loop: bool = False, name: str | None = None) -> ShapeRef:
        """Attach a per-click sound effect to an animation label.

        The cue plays ``delay_ms`` after the labelled effect starts -- on every
        click step, auto timeline effect, trigger sequence or (in previews)
        auto-run trigger.  Provide either ``sound="whoosh"`` (procedural synth
        sound, see ``kd sounds``) or ``path="file.wav"``.  Call after declaring
        the labelled animation.
        """
        import hashlib
        import tempfile
        from .synth import create_sound, write_wav
        if (sound is None) == (path is None):
            raise ValueError("sfx() needs exactly one of sound=<synth name> or path=<wav/mp3>")
        if path is not None:
            audio_path = Path(path)
        else:
            p = dict(params or {})
            sig_key = sound + "|" + "|".join(f"{k}={p[k]!r}" for k in sorted(p)) + f"|g={gain:g}"
            digest = hashlib.md5(sig_key.encode("utf-8")).hexdigest()[:10]
            cache = Path(tempfile.gettempdir()) / "kinetideck_cache" / "sfx"
            cache.mkdir(parents=True, exist_ok=True)
            audio_path = cache / f"{sound}_{digest}.wav"
            if not audio_path.exists():
                sig = create_sound(sound, **p)
                write_wav(audio_path, sig * float(gain))
        return self._add_audio_media(
            audio_path, poster=_transparent_png(), x=0.08, y=0.08, w=0.06, h=0.06, autoplay=False,
            volume=volume, start_ms=0, loop=loop,
            name=name or f"sfx_{label}_{len(self._audio_names) + 1}",
            link=label, link_delay_ms=delay_ms,
        )

    def speaker_icon(self) -> str:
        """Returns the default python-pptx speaker image path (kept for API completeness)."""
        from pptx.shapes.shapetree import SPEAKER_IMAGE_BYTES  # type: ignore
        p = Path(os.environ.get("TEMP", ".")) / "kinetideck_cache" / "speaker.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(SPEAKER_IMAGE_BYTES)
        return str(p)

    def _preview_plan(self) -> dict[str, Any]:
        """Deterministic auto-running preview schedule for this slide (see Timeline.preview_schedule)."""
        transition = self._transition or {}
        if self._timeline is None:
            if self._media:
                plan = Timeline(self, auto=False).preview_schedule(self._media, transition=transition)
            else:
                adv = transition.get("advance_ms")
                dur = float(adv) if adv is not None else 4000.0
                plan = {"slide_duration_ms": max(dur, 100.0), "anim_end_main_ms": 0.0, "content_end_ms": 0.0,
                        "media_end_ms": 0.0, "has_auto_group": False, "has_interactions": False,
                        "click_pause_ms": 700.0, "trigger_pause_ms": 650.0, "between_triggers_ms": 800.0,
                        "default_hold_ms": 900.0, "effects": [], "media_events": []}
        else:
            plan = self._timeline.preview_schedule(self._media, transition=transition)
        return plan

    # --------------------------------------------------------- orchestration
    def animate(self, auto: bool = False) -> Timeline:
        """Return the slide's Timeline (created on first call)."""
        if self._timeline is None:
            self._timeline = Timeline(self, auto=auto)
        elif auto != self._timeline.auto:
            raise ValueError("Slide already has a timeline with a different auto setting")
        return self._timeline

    @property
    def timeline(self) -> Timeline | None:
        return self._timeline

    def trigger(self, trigger_shape: Any) -> Any:
        """Shortcut for ``animate().trigger(trigger_shape)``."""
        return self.animate().trigger(trigger_shape)

    def transition(self, name: str = "fade", *, duration_ms: int = 700,
                   advance_after: int | None = None, direction: str | None = None) -> "SlideBuilder":
        """Configure slide transition (morph/fade/push/wipe/cover/zoom) + optional auto-advance."""
        self._transition = dict(name=name, duration_ms=duration_ms, advance_ms=advance_after, direction=direction)
        return self

    def notes(self, text: str) -> "SlideBuilder":
        """Set speaker notes."""
        self._notes = text
        return self

    # ------------------------------------------------------------- XML apply
    def _apply_xml(self) -> None:
        sld = self.slide._element
        # 1. remove old transition / timing (incl. python-pptx media timing)
        for child in list(sld):
            if child.tag == qn("p:transition") or child.tag == qn("p:timing"):
                sld.remove(child)
            elif child.tag == f"{{{_MC_NS}}}AlternateContent" and child.find(f".//{{{P_NS}}}transition") is not None:
                sld.remove(child)
        # 2. transition
        if self._transition is not None:
            t = self._transition
            xml_t = transition_xml(t.get("name", "fade"), t.get("duration_ms", 700),
                                   t.get("advance_ms"), t.get("direction"))
            if xml_t:
                sld.append(_frag(xml_t))
        # 3. timing
        timing_xml = compile_timing(self._timeline, self._media)
        if timing_xml:
            sld.append(_frag(timing_xml))
        # 4. notes
        if self._notes is not None:
            self.slide.notes_slide.notes_text_frame.text = self._notes


class Deck:
    """A presentation: owns slides, theme and save-time XML finalisation."""

    def __init__(self, title: str = "Untitled", subtitle: str = "", *, theme: Theme | None = None,
                 author: str = "KinetiDeck"):
        self.prs = Presentation()
        self.prs.slide_width = Emu(SLIDE_W_EMU)
        self.prs.slide_height = Emu(SLIDE_H_EMU)
        self.theme = theme or Theme.midnight()
        self.title = title
        self.subtitle = subtitle
        self.author = author
        self.slides: list[SlideBuilder] = []
        self._saved = False
        cp = self.prs.core_properties
        cp.title = title
        cp.subject = subtitle
        cp.author = author
        cp.comments = "Built with KinetiDeck"

    @property
    def width(self) -> float:
        return SLIDE_W_IN

    @property
    def height(self) -> float:
        return SLIDE_H_IN

    def add_slide(self, *, background: str | None = None,
                  gradient: Sequence[tuple[float, str]] | None = None, angle: float = 135.0,
                  transition: str | None = None, transition_ms: int = 700,
                  advance_after_ms: int | None = None) -> SlideBuilder:
        """Append a blank 16:9 slide (themed background applied by default)."""
        layout = self.prs.slide_layouts[6]  # Blank
        slide = self.prs.slides.add_slide(layout)
        sb = SlideBuilder(self, slide, len(self.slides) + 1)
        if background is not None or gradient is not None:
            sb.background(color=background, gradient=gradient, angle=angle)
        elif self.theme.dark:
            sb.background(gradient=[(0.0, self.theme.bg), (1.0, self.theme.bg2)], angle=135.0)
        else:
            sb.background(color=self.theme.bg)
        if transition:
            sb.transition(transition, duration_ms=transition_ms, advance_after=advance_after_ms)
        elif advance_after_ms is not None:
            sb.transition("cut", duration_ms=10, advance_after=advance_after_ms)
        self.slides.append(sb)
        return sb

    def slide(self, i: int) -> SlideBuilder:
        return self.slides[i]

    def describe(self) -> list[dict[str, Any]]:
        """JSON-friendly description of slides, shapes, timelines and media."""
        out = []
        for sb in self.slides:
            tl = sb._timeline
            sched = tl.schedule() if tl is not None and tl else []
            media_desc = []
            for m in sb._media:
                d = dict(m.__dict__)
                ref = sb._shapes_by_id.get(m.shape_id)
                d["shape_name"] = ref.name if ref is not None else str(m.shape_id)
                media_desc.append(d)
            out.append({
                "slide": sb.index,
                "shapes": [{"name": r.name, "id": r.shape_id, "kind": r.kind} for r in sb._shapes.values()],
                "timeline": {
                    "auto": bool(tl.auto) if tl is not None else None,
                    "total_ms": tl.total_ms if tl is not None and tl.auto else None,
                    "click_count": tl.click_count if tl is not None else 0,
                    "schedule": sched,
                },
                "preview": sb._preview_plan(),
                "media": media_desc,
                "transition": sb._transition,
                "notes": sb._notes,
            })
        return out

    def save(self, path: str | os.PathLike, *, write_blueprint: bool = True) -> str:
        """Finalise XML (timing/transitions/notes), patch audio shapes and write .pptx."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        for sb in self.slides:
            sb._apply_xml()
        self.prs.save(str(path))
        audio_patches = []
        for sb in self.slides:
            for nm in sb._audio_names:
                audio_patches.append((str(sb.slide.part.partname), nm))
        if audio_patches:
            patch_audio_in_pptx(path, audio_patches)
        if write_blueprint:
            bp = path.with_suffix(".blueprint.json")
            info = {"title": self.title, "theme": self.theme.name, "slide_count": len(self.slides),
                    "slides": self.describe()}
            bp.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        self._saved = True
        return str(path)
