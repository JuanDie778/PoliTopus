"""Pure-stdlib SVG vector primitives for scientific publication figures.

Uses exclusively Python's standard library (math, xml.etree.ElementTree, dataclasses, typing).
Enforces finite coordinates (zero NaN/Infinity), Okabe-Ito colorblind-safe palette,
exact Wilson 95% binomial confidence intervals, and deterministic XML serialization.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable, Sequence
import xml.etree.ElementTree as ET

# Okabe-Ito colorblind-safe palette + neutral structural UI tones
OKABE_ITO: dict[str, str] = {
    "blue": "#0072B2",
    "vermilion": "#D55E00",
    "bluish_green": "#009E73",
    "orange": "#E69F00",
    "sky_blue": "#56B4E9",
    "reddish_purple": "#CC79A7",
    "yellow": "#F0E442",
    "black": "#111827",
    "charcoal": "#1E293B",
    "slate": "#475569",
    "muted": "#64748B",
    "light_slate": "#94A3B8",
    "border": "#CBD5E1",
    "grid": "#E2E8F0",
    "panel_bg": "#F8FAFC",
    "white": "#FFFFFF",
    "soft_red_bg": "#FEF2F2",
    "soft_red_border": "#FCA5A5",
    "soft_green_bg": "#ECFDF5",
    "soft_green_border": "#6EE7B7",
    "soft_blue_bg": "#EFF6FF",
    "soft_amber_bg": "#FFFBEB",
}

FONT_STACK = (
    'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, '
    '"Helvetica Neue", Arial, sans-serif'
)


def check_finite(value: float | int, name: str = "value") -> float:
    """Validate that a numeric coordinate or metric is strictly finite."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be numeric, got {type(value).__name__}")
    fval = float(value)
    if not math.isfinite(fval):
        raise ValueError(f"Non-finite SVG coordinate/metric in {name}: {value!r}")
    return fval


def fmt(value: float | int, digits: int = 2) -> str:
    """Format a validated finite float deterministically for SVG attributes."""
    fval = check_finite(value)
    if abs(fval) < 1e-12:
        fval = 0.0
    text = f"{fval:.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text if text != "-0" else "0"


def wilson_ci95(
    hits: float | int,
    n_trials: int,
    z_score: float = 1.959963984540054,
) -> tuple[float, float]:
    """Compute exact Wilson score 95% confidence interval for a binomial proportion."""
    if n_trials <= 0:
        raise ValueError(f"n_trials must be positive, got {n_trials}")
    k_val = check_finite(hits, "hits")
    p_hat = max(0.0, min(1.0, k_val / float(n_trials)))
    z2 = z_score * z_score
    denom = 1.0 + z2 / float(n_trials)
    center = (p_hat + z2 / (2.0 * float(n_trials))) / denom
    radicand = max(
        0.0,
        (p_hat * (1.0 - p_hat) / float(n_trials))
        + (z2 / (4.0 * float(n_trials) * float(n_trials))),
    )
    half_width = (z_score * math.sqrt(radicand)) / denom
    low = 0.0 if p_hat == 0.0 else max(0.0, min(1.0, center - half_width))
    high = 1.0 if p_hat == 1.0 else max(0.0, min(1.0, center + half_width))
    return (low, high)


def rate_wilson_ci95(rate: float, n_trials: int) -> tuple[float, float]:
    """Compute Wilson 95% CI from an empirical rate in [0, 1] and sample size n_trials."""
    r_clean = max(0.0, min(1.0, check_finite(rate, "rate")))
    return wilson_ci95(r_clean * float(n_trials), n_trials)


@dataclass(frozen=True)
class LegendItem:
    """Specification for a legend entry."""

    label: str
    color: str
    kind: str = "bar"  # "bar", "line", "dashed", "marker"
    marker: str = "circle"


class SvgCanvas:
    """Deterministic SVG document builder using xml.etree.ElementTree."""

    def __init__(self, width: int, height: int, title: str, desc: str) -> None:
        self.width = int(check_finite(width, "width"))
        self.height = int(check_finite(height, "height"))
        self.root = ET.Element(
            "svg",
            {
                "xmlns": "http://www.w3.org/2000/svg",
                "width": str(self.width),
                "height": str(self.height),
                "viewBox": f"0 0 {self.width} {self.height}",
                "role": "img",
                "aria-label": title,
            },
        )
        title_el = ET.SubElement(self.root, "title")
        title_el.text = title
        desc_el = ET.SubElement(self.root, "desc")
        desc_el.text = desc

        style_el = ET.SubElement(self.root, "style")
        style_el.text = (
            f"text {{ font-family: {FONT_STACK}; fill: {OKABE_ITO['charcoal']}; }}\n"
            f".fig-kicker {{ font-size: 11px; font-weight: 700; fill: {OKABE_ITO['blue']}; letter-spacing: 0.6px; }}\n"
            f".fig-title {{ font-size: 18px; font-weight: 700; fill: {OKABE_ITO['black']}; }}\n"
            f".fig-subtitle {{ font-size: 12.5px; font-weight: 400; fill: {OKABE_ITO['slate']}; }}\n"
            f".panel-title {{ font-size: 13.5px; font-weight: 700; fill: {OKABE_ITO['black']}; }}\n"
            f".panel-subtitle {{ font-size: 11px; font-weight: 400; fill: {OKABE_ITO['muted']}; }}\n"
            f".axis-label {{ font-size: 12px; font-weight: 600; fill: {OKABE_ITO['charcoal']}; }}\n"
            f".tick-label {{ font-size: 11px; font-weight: 400; fill: {OKABE_ITO['slate']}; }}\n"
            f".annot {{ font-size: 10.5px; font-weight: 600; fill: {OKABE_ITO['charcoal']}; }}\n"
            f".annot-muted {{ font-size: 10px; font-weight: 400; fill: {OKABE_ITO['muted']}; }}\n"
            f".legend-text {{ font-size: 11px; font-weight: 500; fill: {OKABE_ITO['charcoal']}; }}\n"
            f".footer-text {{ font-size: 10px; font-weight: 400; fill: {OKABE_ITO['muted']}; }}"
        )

        # Outer card background
        ET.SubElement(
            self.root,
            "rect",
            {
                "x": "0.5",
                "y": "0.5",
                "width": fmt(self.width - 1.0),
                "height": fmt(self.height - 1.0),
                "rx": "8",
                "fill": OKABE_ITO["white"],
                "stroke": OKABE_ITO["border"],
                "stroke-width": "1",
            },
        )

    def group(self, **attrs: str) -> ET.Element:
        """Append and return a <g> group element."""
        return ET.SubElement(self.root, "g", attrs)

    def add_header(self, kicker: str, title: str, subtitle: str) -> None:
        """Render publication figure header at top-left with divider rule."""
        hdr = self.group()
        t_kicker = ET.SubElement(
            hdr, "text", {"x": "28", "y": "26", "class": "fig-kicker"}
        )
        t_kicker.text = kicker
        t_title = ET.SubElement(
            hdr, "text", {"x": "28", "y": "49", "class": "fig-title"}
        )
        t_title.text = title
        t_sub = ET.SubElement(
            hdr, "text", {"x": "28", "y": "68", "class": "fig-subtitle"}
        )
        t_sub.text = subtitle
        ET.SubElement(
            hdr,
            "line",
            {
                "x1": "28",
                "y1": "80",
                "x2": fmt(self.width - 28),
                "y2": "80",
                "stroke": OKABE_ITO["grid"],
                "stroke-width": "1.2",
            },
        )

    def add_footer(self, left_note: str, right_note: str = "") -> None:
        """Render provenance and methodology footer at bottom of canvas."""
        y_line = self.height - 32
        y_text = self.height - 14
        ftr = self.group()
        ET.SubElement(
            ftr,
            "line",
            {
                "x1": "28",
                "y1": fmt(y_line),
                "x2": fmt(self.width - 28),
                "y2": fmt(y_line),
                "stroke": OKABE_ITO["grid"],
                "stroke-width": "1",
            },
        )
        tl = ET.SubElement(
            ftr, "text", {"x": "28", "y": fmt(y_text), "class": "footer-text"}
        )
        tl.text = left_note
        if right_note:
            tr = ET.SubElement(
                ftr,
                "text",
                {
                    "x": fmt(self.width - 28),
                    "y": fmt(y_text),
                    "text-anchor": "end",
                    "class": "footer-text",
                },
            )
            tr.text = right_note

    def add_text(
        self,
        x: float,
        y: float,
        text: str,
        *,
        cls: str = "annot",
        anchor: str = "start",
        fill: str | None = None,
        font_size: float | None = None,
        font_weight: str | None = None,
        rotate: float | None = None,
        parent: ET.Element | None = None,
    ) -> ET.Element:
        """Add a positioned <text> element with finite coordinate checks."""
        target = parent if parent is not None else self.root
        attrs: dict[str, str] = {
            "x": fmt(x),
            "y": fmt(y),
            "class": cls,
            "text-anchor": anchor,
        }
        style_parts: list[str] = []
        if fill is not None:
            style_parts.append(f"fill: {fill}")
        if font_size is not None:
            style_parts.append(f"font-size: {fmt(font_size, 1)}px")
        if font_weight is not None:
            style_parts.append(f"font-weight: {font_weight}")
        if style_parts:
            attrs["style"] = "; ".join(style_parts)
        if rotate is not None:
            attrs["transform"] = f"rotate({fmt(rotate, 1)} {fmt(x)} {fmt(y)})"
        el = ET.SubElement(target, "text", attrs)
        el.text = text
        return el

    def add_rect(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        *,
        fill: str,
        stroke: str = "none",
        stroke_width: float = 1.0,
        rx: float = 0.0,
        opacity: float | None = None,
        parent: ET.Element | None = None,
    ) -> ET.Element:
        """Add a <rect> element with validated dimensions."""
        w_clean = max(0.0, check_finite(width, "rect.width"))
        h_clean = max(0.0, check_finite(height, "rect.height"))
        target = parent if parent is not None else self.root
        attrs: dict[str, str] = {
            "x": fmt(x),
            "y": fmt(y),
            "width": fmt(w_clean),
            "height": fmt(h_clean),
            "fill": fill,
        }
        if stroke != "none":
            attrs["stroke"] = stroke
            attrs["stroke-width"] = fmt(stroke_width)
        if rx > 0.0:
            attrs["rx"] = fmt(rx)
        if opacity is not None:
            attrs["fill-opacity"] = fmt(opacity)
        return ET.SubElement(target, "rect", attrs)

    def add_line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        *,
        stroke: str = "#475569",
        stroke_width: float = 1.2,
        dash: str | None = None,
        opacity: float | None = None,
        parent: ET.Element | None = None,
    ) -> ET.Element:
        """Add a <line> element."""
        target = parent if parent is not None else self.root
        attrs: dict[str, str] = {
            "x1": fmt(x1),
            "y1": fmt(y1),
            "x2": fmt(x2),
            "y2": fmt(y2),
            "stroke": stroke,
            "stroke-width": fmt(stroke_width),
        }
        if dash:
            attrs["stroke-dasharray"] = dash
        if opacity is not None:
            attrs["stroke-opacity"] = fmt(opacity)
        return ET.SubElement(target, "line", attrs)

    def add_badge(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        text: str,
        *,
        bg: str,
        border: str,
        fg: str,
        font_size: float = 10.5,
    ) -> None:
        """Render a clean callout pill/badge with centered text."""
        grp = self.group()
        self.add_rect(
            x,
            y,
            width,
            height,
            fill=bg,
            stroke=border,
            stroke_width=1.1,
            rx=5.0,
            parent=grp,
        )
        self.add_text(
            x + width / 2.0,
            y + height / 2.0 + 3.8,
            text,
            cls="annot",
            anchor="middle",
            fill=fg,
            font_size=font_size,
            font_weight="700",
            parent=grp,
        )

    def add_legend(
        self,
        items: Sequence[LegendItem],
        x: float,
        y: float,
        *,
        cols: int = 1,
        col_width: float = 210.0,
        row_height: float = 20.0,
        bg: str = OKABE_ITO["white"],
        border: str = OKABE_ITO["border"],
    ) -> None:
        """Render a boxed multi-column legend with swatches/markers."""
        if not items:
            return
        n_cols = max(1, cols)
        n_rows = int(math.ceil(len(items) / float(n_cols)))
        pad_x = 12.0
        pad_y = 8.0
        box_w = n_cols * col_width + 2.0 * pad_x - 8.0
        box_h = n_rows * row_height + 2.0 * pad_y - 4.0
        grp = self.group()
        self.add_rect(
            x,
            y,
            box_w,
            box_h,
            fill=bg,
            stroke=border,
            stroke_width=1.0,
            rx=6.0,
            parent=grp,
        )
        for idx, item in enumerate(items):
            r_idx = idx // n_cols
            c_idx = idx % n_cols
            ix = x + pad_x + c_idx * col_width
            iy = y + pad_y + r_idx * row_height + 8.0
            if item.kind == "bar":
                self.add_rect(
                    ix,
                    iy - 6.0,
                    14.0,
                    11.0,
                    fill=item.color,
                    rx=2.0,
                    parent=grp,
                )
            elif item.kind in ("line", "dashed"):
                dash = "5,3" if item.kind == "dashed" else None
                self.add_line(
                    ix,
                    iy - 0.5,
                    ix + 18.0,
                    iy - 0.5,
                    stroke=item.color,
                    stroke_width=2.4,
                    dash=dash,
                    parent=grp,
                )
                draw_marker_px(
                    grp,
                    ix + 9.0,
                    iy - 0.5,
                    shape=item.marker,
                    size=4.0,
                    fill=item.color,
                )
            else:
                draw_marker_px(
                    grp,
                    ix + 7.0,
                    iy - 0.5,
                    shape=item.marker,
                    size=5.0,
                    fill=item.color,
                )
            self.add_text(
                ix + 24.0,
                iy + 3.5,
                item.label,
                cls="legend-text",
                anchor="start",
                parent=grp,
            )

    def to_svg_string(self) -> str:
        """Serialize to validated UTF-8 LF SVG XML string."""
        ET.indent(self.root, space="  ")
        xml_body = ET.tostring(self.root, encoding="unicode")
        svg_text = f'<?xml version="1.0" encoding="UTF-8"?>\n{xml_body}\n'
        svg_text = svg_text.replace("\r\n", "\n").replace("\r", "\n")
        for bad_token in ("NaN", "Infinity", "-Infinity"):
            if bad_token in svg_text:
                raise ValueError(f"Forbidden token {bad_token!r} detected in SVG output")
        # Self-validate XML parse
        ET.fromstring(svg_text)
        return svg_text


def draw_marker_px(
    parent: ET.Element,
    px: float,
    py: float,
    *,
    shape: str = "circle",
    size: float = 4.8,
    fill: str = "#0072B2",
    stroke: str = "#FFFFFF",
    stroke_width: float = 1.3,
) -> ET.Element:
    """Draw a vector point marker at pixel coordinates (px, py)."""
    s = check_finite(size, "marker.size")
    x = check_finite(px, "marker.px")
    y = check_finite(py, "marker.py")
    if shape == "square":
        return ET.SubElement(
            parent,
            "rect",
            {
                "x": fmt(x - s),
                "y": fmt(y - s),
                "width": fmt(2.0 * s),
                "height": fmt(2.0 * s),
                "fill": fill,
                "stroke": stroke,
                "stroke-width": fmt(stroke_width),
                "rx": "1.5",
            },
        )
    if shape == "diamond":
        s_d = s * 1.25
        pts = (
            f"{fmt(x)},{fmt(y - s_d)} "
            f"{fmt(x + s_d)},{fmt(y)} "
            f"{fmt(x)},{fmt(y + s_d)} "
            f"{fmt(x - s_d)},{fmt(y)}"
        )
        return ET.SubElement(
            parent,
            "polygon",
            {
                "points": pts,
                "fill": fill,
                "stroke": stroke,
                "stroke-width": fmt(stroke_width),
            },
        )
    if shape == "triangle":
        s_t = s * 1.25
        pts = (
            f"{fmt(x)},{fmt(y - s_t)} "
            f"{fmt(x + s_t)},{fmt(y + s_t * 0.85)} "
            f"{fmt(x - s_t)},{fmt(y + s_t * 0.85)}"
        )
        return ET.SubElement(
            parent,
            "polygon",
            {
                "points": pts,
                "fill": fill,
                "stroke": stroke,
                "stroke-width": fmt(stroke_width),
            },
        )
    return ET.SubElement(
        parent,
        "circle",
        {
            "cx": fmt(x),
            "cy": fmt(y),
            "r": fmt(s),
            "fill": fill,
            "stroke": stroke,
            "stroke-width": fmt(stroke_width),
        },
    )


class PlotBox:
    """2D Cartesian coordinate mapper and axis/error-bar renderer inside an SvgCanvas."""

    def __init__(
        self,
        canvas: SvgCanvas,
        x: float,
        y: float,
        width: float,
        height: float,
        x_min: float,
        x_max: float,
        y_min: float,
        y_max: float,
    ) -> None:
        self.canvas = canvas
        self.x = check_finite(x, "box.x")
        self.y = check_finite(y, "box.y")
        self.width = check_finite(width, "box.width")
        self.height = check_finite(height, "box.height")
        self.x_min = check_finite(x_min, "box.x_min")
        self.x_max = check_finite(x_max, "box.x_max")
        self.y_min = check_finite(y_min, "box.y_min")
        self.y_max = check_finite(y_max, "box.y_max")
        if self.x_max <= self.x_min:
            raise ValueError("x_max must exceed x_min")
        if self.y_max <= self.y_min:
            raise ValueError("y_max must exceed y_min")
        self.layer_bg = canvas.group()
        self.layer_grid = canvas.group()
        self.layer_data = canvas.group()
        self.layer_annot = canvas.group()

    def sx(self, val_x: float) -> float:
        """Map data X to pixel X."""
        vx = check_finite(val_x, "val_x")
        frac = (vx - self.x_min) / (self.x_max - self.x_min)
        return self.x + frac * self.width

    def sy(self, val_y: float) -> float:
        """Map data Y to pixel Y (SVG top-down)."""
        vy = check_finite(val_y, "val_y")
        frac = (vy - self.y_min) / (self.y_max - self.y_min)
        return self.y + self.height - frac * self.height

    def draw_frame(
        self,
        panel_title: str = "",
        panel_subtitle: str = "",
        bg: str = OKABE_ITO["panel_bg"],
    ) -> None:
        """Draw panel background, border, and non-overlapping header above the plot."""
        self.canvas.add_rect(
            self.x,
            self.y,
            self.width,
            self.height,
            fill=bg,
            stroke=OKABE_ITO["border"],
            stroke_width=1.0,
            parent=self.layer_bg,
        )
        if panel_title and panel_subtitle:
            self.canvas.add_text(
                self.x,
                self.y - 24.0,
                panel_title,
                cls="panel-title",
                parent=self.layer_annot,
            )
            self.canvas.add_text(
                self.x,
                self.y - 8.0,
                panel_subtitle,
                cls="panel-subtitle",
                parent=self.layer_annot,
            )
        elif panel_title:
            self.canvas.add_text(
                self.x,
                self.y - 10.0,
                panel_title,
                cls="panel-title",
                parent=self.layer_annot,
            )

    def draw_x_axis(
        self,
        ticks: Iterable[tuple[float, str]],
        label: str = "",
        *,
        grid: bool = True,
        label_offset: float = 38.0,
        rotate_ticks: float | None = None,
    ) -> None:
        """Render bottom X axis ticks, optional vertical gridlines, and unit label."""
        y_bot = self.y + self.height
        self.canvas.add_line(
            self.x,
            y_bot,
            self.x + self.width,
            y_bot,
            stroke=OKABE_ITO["slate"],
            stroke_width=1.2,
            parent=self.layer_grid,
        )
        for v_tick, t_label in ticks:
            px = self.sx(v_tick)
            if grid and self.x < px < self.x + self.width:
                self.canvas.add_line(
                    px,
                    self.y,
                    px,
                    y_bot,
                    stroke=OKABE_ITO["grid"],
                    stroke_width=1.0,
                    parent=self.layer_grid,
                )
            self.canvas.add_line(
                px,
                y_bot,
                px,
                y_bot + 5.0,
                stroke=OKABE_ITO["slate"],
                stroke_width=1.1,
                parent=self.layer_grid,
            )
            if t_label:
                if rotate_ticks is not None:
                    self.canvas.add_text(
                        px,
                        y_bot + 15.0,
                        t_label,
                        cls="tick-label",
                        anchor="end",
                        rotate=rotate_ticks,
                        parent=self.layer_annot,
                    )
                else:
                    self.canvas.add_text(
                        px,
                        y_bot + 17.0,
                        t_label,
                        cls="tick-label",
                        anchor="middle",
                        parent=self.layer_annot,
                    )
        if label:
            self.canvas.add_text(
                self.x + self.width / 2.0,
                y_bot + label_offset,
                label,
                cls="axis-label",
                anchor="middle",
                parent=self.layer_annot,
            )

    def draw_y_axis(
        self,
        ticks: Iterable[tuple[float, str]],
        label: str = "",
        *,
        grid: bool = True,
        label_offset: float = 50.0,
    ) -> None:
        """Render left Y axis ticks, optional horizontal gridlines, and rotated unit label."""
        self.canvas.add_line(
            self.x,
            self.y,
            self.x,
            self.y + self.height,
            stroke=OKABE_ITO["slate"],
            stroke_width=1.2,
            parent=self.layer_grid,
        )
        for v_tick, t_label in ticks:
            py = self.sy(v_tick)
            if grid and self.y < py < self.y + self.height:
                self.canvas.add_line(
                    self.x,
                    py,
                    self.x + self.width,
                    py,
                    stroke=OKABE_ITO["grid"],
                    stroke_width=1.0,
                    parent=self.layer_grid,
                )
            self.canvas.add_line(
                self.x - 5.0,
                py,
                self.x,
                py,
                stroke=OKABE_ITO["slate"],
                stroke_width=1.1,
                parent=self.layer_grid,
            )
            if t_label:
                self.canvas.add_text(
                    self.x - 9.0,
                    py + 3.8,
                    t_label,
                    cls="tick-label",
                    anchor="end",
                    parent=self.layer_annot,
                )
        if label:
            self.canvas.add_text(
                self.x - label_offset,
                self.y + self.height / 2.0,
                label,
                cls="axis-label",
                anchor="middle",
                rotate=-90.0,
                parent=self.layer_annot,
            )

    def draw_hline(
        self,
        val_y: float,
        color: str,
        *,
        dash: str | None = "5,4",
        width: float = 1.5,
        label: str = "",
        label_x_frac: float = 0.985,
        label_dy: float = -5.5,
        anchor: str = "end",
    ) -> None:
        """Draw horizontal reference threshold line inside plot box."""
        py = self.sy(val_y)
        self.canvas.add_line(
            self.x,
            py,
            self.x + self.width,
            py,
            stroke=color,
            stroke_width=width,
            dash=dash,
            parent=self.layer_grid,
        )
        if label:
            self.canvas.add_text(
                self.x + self.width * label_x_frac,
                py + label_dy,
                label,
                cls="annot",
                anchor=anchor,
                fill=color,
                font_size=10.0,
                parent=self.layer_annot,
            )

    def draw_vline(
        self,
        val_x: float,
        color: str,
        *,
        dash: str | None = "5,4",
        width: float = 1.5,
        label: str = "",
        label_y_frac: float = 0.06,
        label_dx: float = 5.0,
        anchor: str = "start",
    ) -> None:
        """Draw vertical reference threshold line inside plot box."""
        px = self.sx(val_x)
        self.canvas.add_line(
            px,
            self.y,
            px,
            self.y + self.height,
            stroke=color,
            stroke_width=width,
            dash=dash,
            parent=self.layer_grid,
        )
        if label:
            self.canvas.add_text(
                px + label_dx,
                self.y + self.height * label_y_frac,
                label,
                cls="annot",
                anchor=anchor,
                fill=color,
                font_size=10.0,
                parent=self.layer_annot,
            )

    def draw_error_bar_v(
        self,
        px: float,
        val_low: float,
        val_high: float,
        *,
        color: str = OKABE_ITO["black"],
        cap_px: float = 3.8,
        stroke_width: float = 1.4,
    ) -> None:
        """Draw vertical Wilson 95% CI error bar at pixel X between data Y bounds."""
        py_low = self.sy(max(self.y_min, min(self.y_max, val_low)))
        py_high = self.sy(max(self.y_min, min(self.y_max, val_high)))
        self.canvas.add_line(
            px,
            py_low,
            px,
            py_high,
            stroke=color,
            stroke_width=stroke_width,
            parent=self.layer_data,
        )
        self.canvas.add_line(
            px - cap_px,
            py_low,
            px + cap_px,
            py_low,
            stroke=color,
            stroke_width=stroke_width,
            parent=self.layer_data,
        )
        self.canvas.add_line(
            px - cap_px,
            py_high,
            px + cap_px,
            py_high,
            stroke=color,
            stroke_width=stroke_width,
            parent=self.layer_data,
        )

    def draw_error_bar_h(
        self,
        py: float,
        val_low: float,
        val_high: float,
        *,
        color: str = OKABE_ITO["black"],
        cap_px: float = 3.8,
        stroke_width: float = 1.4,
    ) -> None:
        """Draw horizontal Wilson 95% CI error bar at pixel Y between data X bounds."""
        px_low = self.sx(max(self.x_min, min(self.x_max, val_low)))
        px_high = self.sx(max(self.x_min, min(self.x_max, val_high)))
        self.canvas.add_line(
            px_low,
            py,
            px_high,
            py,
            stroke=color,
            stroke_width=stroke_width,
            parent=self.layer_data,
        )
        self.canvas.add_line(
            px_low,
            py - cap_px,
            px_low,
            py + cap_px,
            stroke=color,
            stroke_width=stroke_width,
            parent=self.layer_data,
        )
        self.canvas.add_line(
            px_high,
            py - cap_px,
            px_high,
            py + cap_px,
            stroke=color,
            stroke_width=stroke_width,
            parent=self.layer_data,
        )

    def draw_polyline(
        self,
        points: Sequence[tuple[float, float]],
        *,
        color: str,
        width: float = 2.4,
        dash: str | None = None,
    ) -> None:
        """Draw a connected polyline across data (x, y) pairs."""
        if len(points) < 2:
            return
        pt_str = " ".join(f"{fmt(self.sx(vx))},{fmt(self.sy(vy))}" for vx, vy in points)
        attrs: dict[str, str] = {
            "points": pt_str,
            "fill": "none",
            "stroke": color,
            "stroke-width": fmt(width),
            "stroke-linejoin": "round",
            "stroke-linecap": "round",
        }
        if dash:
            attrs["stroke-dasharray"] = dash
        ET.SubElement(self.layer_data, "polyline", attrs)

    def draw_point(
        self,
        val_x: float,
        val_y: float,
        *,
        shape: str = "circle",
        size: float = 4.8,
        fill: str = OKABE_ITO["blue"],
        stroke: str = OKABE_ITO["white"],
        stroke_width: float = 1.3,
    ) -> None:
        """Draw a marker at data coordinates (val_x, val_y)."""
        draw_marker_px(
            self.layer_data,
            self.sx(val_x),
            self.sy(val_y),
            shape=shape,
            size=size,
            fill=fill,
            stroke=stroke,
            stroke_width=stroke_width,
        )
