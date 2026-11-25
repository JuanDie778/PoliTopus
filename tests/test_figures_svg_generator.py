"""Verification suite for the zero-dependency SVG/HTML figure generator (W3-A).

Validates:
1. Deterministic byte-for-byte execution of `build_all_figures` in 1 thread (`--workers 1`).
2. Strict `xml.etree.ElementTree` parsing, size > 1 KB, Okabe-Ito palette, Wilson 95% CIs,
   zero text overlaps, and absence of `NaN`/`Infinity` across all 6 `.svg` figures.
3. Offline-ready self-contained `index.html` (4 required tabs, 6 figures, tabular summaries,
   zero external CDN/HTTP requests).
4. Strict UTF-8 + LF (`\n`, zero `CRLF`) line endings across all W3-A deliverables.
5. Static AST/source purity (stdlib-only, zero `hash()`, zero references to forbidden vault
   paths/formats) and runtime read-audit proving ONLY the 7 permitted JSON files are read
   (`s2_oos_files_opened_count == 0`).
"""

from __future__ import annotations

import ast
from html.parser import HTMLParser
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import pytest

from scripts.figures.build_all_figures import (
    ALLOWED_INPUT_RELPATHS,
    DEFAULT_OUTPUT_DIR,
    EXPECTED_SVG_FILENAMES,
    REPO_ROOT,
    build_all_figures,
)
from scripts.figures.build_stage2_figures import (
    ALL_SVG_FILENAMES,
    STAGE2_SVG_FILENAMES,
    build_stage2_figures,
)
from scripts.figures.svg_primitives import OKABE_ITO, check_finite, wilson_ci95


class _OfflineHTMLValidator(HTMLParser):
    """Lightweight stdlib HTML5 structure and external-resource auditor."""

    def __init__(self) -> None:
        super().__init__()
        self.external_urls: list[str] = []
        self.svg_count = 0
        self.table_count = 0
        self.tab_labels: list[str] = []
        self._in_tab_btn = False
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "svg":
            self.svg_count += 1
        elif tag == "table":
            self.table_count += 1
        elif tag == "button" and attr_map.get("role") == "tab":
            self._in_tab_btn = True
            self._buf = []

        for attr_name in ("src", "href", "action", "poster", "data"):
            val = attr_map.get(attr_name)
            if val and (
                val.startswith("http://")
                or val.startswith("https://")
                or val.startswith("//")
            ):
                self.external_urls.append(f"{tag}[{attr_name}={val}]")

    def handle_data(self, data: str) -> None:
        if self._in_tab_btn:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "button" and self._in_tab_btn:
            self._in_tab_btn = False
            self.tab_labels.append("".join(self._buf).strip())


def test_wilson_ci95_and_finite_guards() -> None:
    """Verify exact Wilson 95% CI calibration match and NaN/Inf rejection."""
    lo, hi = wilson_ci95(3, 1000)
    assert abs(lo - 0.00102) < 1e-4
    assert abs(hi - 0.00878) < 1e-4

    lo0, hi0 = wilson_ci95(0, 1000)
    assert lo0 == 0.0
    assert 0.003 < hi0 < 0.004

    with pytest.raises(ValueError, match="Non-finite"):
        check_finite(float("nan"))
    with pytest.raises(ValueError, match="Non-finite"):
        check_finite(float("inf"))
    with pytest.raises(ValueError, match="single-threaded"):
        build_all_figures(workers=2)


def _assert_committed_svgs_valid(filenames: tuple[str, ...]) -> None:
    """Validate XML structure, size, Okabe-Ito palette, finite tokens, and zero text overlap."""
    ns = {"svg": "http://www.w3.org/2000/svg"}
    cls_fs = {
        "fig-kicker": 11.0,
        "fig-title": 18.0,
        "fig-subtitle": 12.5,
        "panel-title": 13.5,
        "panel-subtitle": 11.0,
        "axis-label": 12.0,
        "tick-label": 11.0,
        "annot": 10.5,
        "annot-muted": 10.0,
        "legend-text": 11.0,
        "footer-text": 10.0,
    }
    okabe_hex_values = {c.lower() for c in OKABE_ITO.values()}

    for fname in filenames:
        svg_path = DEFAULT_OUTPUT_DIR / fname
        assert svg_path.is_file(), f"Missing SVG deliverable: {svg_path}"
        raw = svg_path.read_bytes()
        assert len(raw) > 1024, f"SVG too small ({len(raw)} B): {fname}"
        assert b"\r" not in raw, f"CR/CRLF detected in {fname}"

        text = raw.decode("utf-8")
        for bad in ("NaN", "Infinity", "-Infinity"):
            assert bad not in text, f"Forbidden non-finite token {bad!r} in {fname}"

        root = ET.fromstring(text)
        assert root.tag == "{http://www.w3.org/2000/svg}svg"
        assert root.find("svg:title", ns) is not None
        assert root.find("svg:desc", ns) is not None

        # Confirm Okabe-Ito palette usage
        lower_text = text.lower()
        assert any(hx in lower_text for hx in ("#0072b2", "#d55e00", "#009e73"))
        for m_hex in re.findall(r"#[0-9a-fA-F]{6}", text):
            assert m_hex.lower() in okabe_hex_values, f"Unexpected color {m_hex} in {fname}"

        # Confirm zero text bounding-box overlap and canvas bounds compliance
        width = float(root.attrib["width"])
        height = float(root.attrib["height"])
        boxes: list[tuple[float, float, float, float, str]] = []
        for t_el in root.findall(".//svg:text", ns):
            label = (t_el.text or "").strip()
            if not label:
                continue
            x = float(t_el.attrib["x"])
            y = float(t_el.attrib["y"])
            fs = cls_fs.get(t_el.attrib.get("class", "annot"), 11.0)
            m_fs = re.search(r"font-size:\s*([0-9.]+)px", t_el.attrib.get("style", ""))
            if m_fs:
                fs = float(m_fs.group(1))
            anc = t_el.attrib.get("text-anchor", "start")
            rot = t_el.attrib.get("transform", "")
            w_est = len(label) * fs * 0.54
            h_est = fs * 1.05
            if "rotate(-90" in rot:
                bx0, bx1 = x - h_est * 0.7, x + h_est * 0.3
                by0, by1 = y - w_est / 2.0, y + w_est / 2.0
            else:
                if anc == "middle":
                    bx0 = x - w_est / 2.0
                elif anc == "end":
                    bx0 = x - w_est
                else:
                    bx0 = x
                bx1 = bx0 + w_est
                by0, by1 = y - h_est * 0.82, y + h_est * 0.22
            assert bx0 >= 1.0 and bx1 <= width - 1.0, f"Text out of X bounds in {fname}: {label!r}"
            assert by0 >= 1.0 and by1 <= height - 1.0, f"Text out of Y bounds in {fname}: {label!r}"
            boxes.append((bx0, by0, bx1, by1, label))

        for i, b1 in enumerate(boxes):
            for b2 in boxes[i + 1 :]:
                ix = min(b1[2], b2[2]) - max(b1[0], b2[0])
                iy = min(b1[3], b2[3]) - max(b1[1], b2[1])
                assert not (ix > 2.0 and iy > 1.5), (
                    f"Overlapping labels in {fname}: {b1[4]!r} vs {b2[4]!r}"
                )


def test_committed_svgs_xml_size_nan_and_layout() -> None:
    """Validate all 6 pre-Stage 2 committed SVG figures in reports/figures_v2_preview/."""
    _assert_committed_svgs_valid(EXPECTED_SVG_FILENAMES)


def test_committed_stage2_svgs_xml_size_nan_and_layout() -> None:
    """Validate all 4 Stage 2 Global SVG figures (fig07-fig10) in reports/figures_v2_preview/."""
    _assert_committed_svgs_valid(STAGE2_SVG_FILENAMES)


def test_index_html_offline_validity_and_tabs() -> None:
    """Validate offline readiness, required tabs, embedded SVGs (fig01-fig10), and tables in index.html."""
    html_path = DEFAULT_OUTPUT_DIR / "index.html"
    assert html_path.is_file()
    raw = html_path.read_bytes()
    assert len(raw) > 1024
    assert b"\r" not in raw

    html_text = raw.decode("utf-8")
    for bad in ("NaN", "Infinity", "-Infinity"):
        assert bad not in html_text

    # Strip W3C SVG namespace declarations and confirm zero external http(s) URLs anywhere
    stripped_ns = html_text.replace('xmlns="http://www.w3.org/2000/svg"', "")
    assert "http://" not in stripped_ns
    assert "https://" not in stripped_ns
    assert "@import" not in stripped_ns

    validator = _OfflineHTMLValidator()
    validator.feed(html_text)
    assert validator.external_urls == []
    assert validator.svg_count == 10
    assert validator.table_count >= 7

    for required_tab in (
        "Stage 2 Veredictos",
        "Stage 2 Paneles & 3B",
        "Stage 1",
        "Oráculos",
        "Sensibilidad",
        "Preparación 47p",
    ):
        assert required_tab in validator.tab_labels

    for fname in ALL_SVG_FILENAMES:
        assert f'href="{fname}"' in html_text


def test_deterministic_rebuild_and_runtime_input_quarantine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify byte-exact determinism of fig01-fig06 and prove ONLY the 7 allowed JSONs are read."""
    opened_repo_relpaths: list[str] = []
    orig_read_bytes = Path.read_bytes
    orig_read_text = Path.read_text

    def _tracked_read_bytes(self: Path) -> bytes:
        resolved = self.resolve()
        if resolved.is_relative_to(REPO_ROOT):
            opened_repo_relpaths.append(resolved.relative_to(REPO_ROOT).as_posix())
        return orig_read_bytes(self)

    def _tracked_read_text(self: Path, *args: object, **kwargs: object) -> str:
        resolved = self.resolve()
        if resolved.is_relative_to(REPO_ROOT):
            opened_repo_relpaths.append(resolved.relative_to(REPO_ROOT).as_posix())
        return orig_read_text(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "read_bytes", _tracked_read_bytes)
    monkeypatch.setattr(Path, "read_text", _tracked_read_text)

    out1 = tmp_path / "run_1"
    out2 = tmp_path / "run_2"
    res1 = build_all_figures(output_dir=out1, workers=1)
    res2 = build_all_figures(output_dir=out2, workers=1)

    assert res1["s2_oos_files_opened_count"] == 0
    assert res2["s2_oos_files_opened_count"] == 0

    allowed_set = set(ALLOWED_INPUT_RELPATHS.values())
    assert len(allowed_set) == 7
    assert set(opened_repo_relpaths) == allowed_set

    for fname in EXPECTED_SVG_FILENAMES:
        b1 = orig_read_bytes(out1 / fname)
        b2 = orig_read_bytes(out2 / fname)
        b_committed = orig_read_bytes(DEFAULT_OUTPUT_DIR / fname)
        assert b1 == b2, f"Non-deterministic output in {fname}"
        assert b1 == b_committed, f"Committed {fname} out of sync with generator"

    assert orig_read_bytes(out1 / "index.html") == orig_read_bytes(out2 / "index.html")


def test_stage2_deterministic_rebuild_and_index_sync(tmp_path: Path) -> None:
    """Verify byte-exact determinism of fig07-fig10 and unified index.html."""
    with pytest.raises(ValueError, match="single-threaded"):
        build_stage2_figures(workers=2)

    out1 = tmp_path / "s2_run_1"
    out2 = tmp_path / "s2_run_2"
    build_stage2_figures(output_dir=out1, workers=1, update_index=True)
    build_stage2_figures(output_dir=out2, workers=1, update_index=True)

    for fname in (*STAGE2_SVG_FILENAMES, "index.html"):
        b1 = (out1 / fname).read_bytes()
        b2 = (out2 / fname).read_bytes()
        b_committed = (DEFAULT_OUTPUT_DIR / fname).read_bytes()
        assert b1 == b2, f"Non-deterministic Stage 2 output in {fname}"
        assert b1 == b_committed, f"Committed {fname} out of sync with build_stage2_figures"


def test_source_files_ast_purity_utf8_lf_and_zero_vault_refs() -> None:
    """Verify stdlib-only imports, zero hash(), UTF-8 LF, and zero vault references."""
    figures_dir = REPO_ROOT / "scripts" / "figures"
    py_files = sorted(figures_dir.glob("*.py"))
    assert [p.name for p in py_files] == [
        "__init__.py",
        "build_all_figures.py",
        "build_stage2_figures.py",
        "svg_primitives.py",
    ]

    forbidden_imports = {
        "matplotlib",
        "seaborn",
        "plotly",
        "pandas",
        "pyarrow",
        "numpy",
        "scipy",
        "politopus",
        "etl",
    }
    forbidden_substrings = (
        "data/canonical/by_country",
        "by_country",
        "aggregates/",
        ".npz",
        ".parquet",
        "data/raw",
    )

    for py_path in py_files:
        raw = py_path.read_bytes()
        assert b"\r" not in raw, f"CR/CRLF found in {py_path}"
        assert raw.endswith(b"\n")
        source = raw.decode("utf-8")

        for bad_sub in forbidden_substrings:
            assert bad_sub not in source, f"Forbidden vault reference {bad_sub!r} in {py_path.name}"

        tree = ast.parse(source, filename=str(py_path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    assert root_mod not in forbidden_imports
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_mod = node.module.split(".")[0]
                assert root_mod not in forbidden_imports
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id != "hash", f"Non-deterministic hash() call in {py_path.name}"

    this_test_raw = Path(__file__).read_bytes()
    assert b"\r" not in this_test_raw
    assert this_test_raw.endswith(b"\n")
