"""
extractor.py — SVG Metadata Extraction Module
Extracts rich metadata from SVG files for dataset construction.
Uses lxml for parsing with a graceful fallback to stdlib xml.etree.ElementTree.
"""

import os
import re
import xml.etree.ElementTree as StdET
from typing import Any, Dict, List, Optional, Tuple

# ── Try lxml, fall back to stdlib ─────────────────────────────────────────────
try:
    from lxml import etree as ET  # type: ignore

    _LXML_AVAILABLE = True
except ImportError:
    ET = None  # type: ignore
    _LXML_AVAILABLE = False

# Auto-increment counter (module-level state, reset via reset_counter())
_ID_COUNTER = 0

SVG_NS = "http://www.w3.org/2000/svg"

# ─── Named colors we recognise (subset — for heuristics only) ────────────────
CSS_NAMED_COLORS = {
    "black", "white", "red", "green", "blue", "yellow", "orange",
    "purple", "pink", "gray", "grey", "brown", "cyan", "magenta",
    "lime", "navy", "teal", "maroon", "olive", "silver", "gold",
    "transparent", "none",
}

# Complexity normalisation cap (paths + groups + transforms + filters)
_COMPLEXITY_CAP = 200


# ─── Public API ───────────────────────────────────────────────────────────────

def reset_counter() -> None:
    """Reset the auto-increment ID counter to zero."""
    global _ID_COUNTER
    _ID_COUNTER = 0


def extract_metadata(filepath: str) -> Dict[str, Any]:
    """
    Extract rich metadata from a single SVG file.

    Args:
        filepath: Absolute or relative path to the SVG file.

    Returns:
        A dict with all metadata fields. Never raises; returns a
        partial/default record on any error.
    """
    global _ID_COUNTER
    _ID_COUNTER += 1
    svg_id = f"svg_{_ID_COUNTER:05d}"

    # ── Defaults (ML-ready: no None values) ─────────────────────────────────
    defaults: Dict[str, Any] = {
        "id": svg_id,
        "filename": os.path.basename(filepath),
        "source": os.path.basename(os.path.dirname(os.path.abspath(filepath))),
        "width": "",
        "height": "",
        "viewBox": "",
        "path_count": 0,
        "element_count": 0,
        "group_count": 0,
        "transform_count": 0,
        "has_animation": False,
        "has_text": False,
        "has_gradient": False,
        "has_clip_path": False,
        "color_count": 0,
        "unique_colors": [],
        "complexity_score": 0.0,
        "file_size_bytes": 0,
        "license": "unknown",
    }

    if not os.path.isfile(filepath):
        return defaults

    try:
        defaults["file_size_bytes"] = os.path.getsize(filepath)
    except OSError:
        pass

    try:
        root = _parse_svg(filepath)
    except Exception:
        return defaults

    if root is None:
        return defaults

    # ── Collect all descendant elements ──────────────────────────────────────
    all_elements = list(_iter_elements(root))
    element_count = len(all_elements)

    # Helper: local tag name (strips namespace)
    def local(tag: str) -> str:
        return tag.split("}")[-1] if "}" in tag else tag

    # ── Counts ────────────────────────────────────────────────────────────────
    tag_locals = [local(el.tag) for el in all_elements]
    path_count = tag_locals.count("path")
    group_count = tag_locals.count("g")
    filter_count = tag_locals.count("filter")

    transform_count = sum(
        1
        for el in all_elements
        if _get_attr(el, "transform") not in ("", None)
    )

    has_animation = any(
        t in ("animate", "animateTransform", "animateMotion", "set")
        for t in tag_locals
    )
    has_text = any(t in ("text", "tspan") for t in tag_locals)
    has_gradient = any(
        t in ("linearGradient", "radialGradient") for t in tag_locals
    )
    has_clip_path = "clipPath" in tag_locals

    # ── Dimensions ───────────────────────────────────────────────────────────
    width = _get_attr(root, "width") or ""
    height = _get_attr(root, "height") or ""
    view_box = _get_attr(root, "viewBox") or _get_attr(root, "viewbox") or ""

    # ── Colors ────────────────────────────────────────────────────────────────
    unique_colors = _collect_colors(all_elements)
    color_count = len(unique_colors)

    # ── Complexity score ─────────────────────────────────────────────────────
    raw = (
        path_count * 0.4
        + group_count * 0.2
        + transform_count * 0.2
        + filter_count * 0.2
    )
    complexity_score = round(min(raw / _COMPLEXITY_CAP, 1.0), 4)

    return {
        "id": svg_id,
        "filename": os.path.basename(filepath),
        "source": os.path.basename(os.path.dirname(os.path.abspath(filepath))),
        "width": width,
        "height": height,
        "viewBox": view_box,
        "path_count": path_count,
        "element_count": element_count,
        "group_count": group_count,
        "transform_count": transform_count,
        "has_animation": has_animation,
        "has_text": has_text,
        "has_gradient": has_gradient,
        "has_clip_path": has_clip_path,
        "color_count": color_count,
        "unique_colors": unique_colors,
        "complexity_score": complexity_score,
        "file_size_bytes": defaults["file_size_bytes"],
        "license": "unknown",
    }


# ─── Internal helpers ─────────────────────────────────────────────────────────

def _parse_svg(filepath: str):
    """Parse an SVG file and return the root element (lxml or stdlib)."""
    if _LXML_AVAILABLE and ET is not None:
        try:
            parser = ET.XMLParser(recover=True, remove_comments=True)
            tree = ET.parse(filepath, parser)
            return tree.getroot()
        except Exception:
            pass  # fall through to stdlib

    # stdlib fallback
    tree = StdET.parse(filepath)
    return tree.getroot()


def _iter_elements(root):
    """Yield all elements (root + all descendants)."""
    yield root
    for child in root.iter():
        if child is not root:
            yield child


def _get_attr(element, attr: str) -> Optional[str]:
    """Get an attribute value regardless of namespace prefix."""
    val = element.get(attr)
    if val is not None:
        return val
    # Try without namespace
    for key, v in element.attrib.items() if hasattr(element, "attrib") else []:
        if key.split("}")[-1] == attr:
            return v
    return None


def _collect_colors(elements) -> List[str]:
    """
    Extract unique color values from fill and stroke attributes.
    Returns a sorted list of hex colours and/or named colours.
    """
    raw_colors: set = set()
    color_attrs = ("fill", "stroke", "stop-color", "color")

    for el in elements:
        for attr in color_attrs:
            val = _get_attr(el, attr)
            if val:
                # Also scan inline style
                val_clean = _normalize_color(val.strip().lower())
                if val_clean:
                    raw_colors.add(val_clean)
        # Parse style attribute
        style_val = _get_attr(el, "style") or ""
        if style_val:
            for prop in style_val.split(";"):
                if ":" in prop:
                    k, v = prop.split(":", 1)
                    if k.strip() in color_attrs:
                        c = _normalize_color(v.strip().lower())
                        if c:
                            raw_colors.add(c)

    # Remove non-colors
    filtered = {c for c in raw_colors if c not in ("none", "inherit", "currentcolor", "")}
    return sorted(filtered)


def _normalize_color(value: str) -> str:
    """Return a normalised colour string or empty string if not a colour."""
    value = value.strip().lower()
    if not value:
        return ""
    if value.startswith("#") and len(value) in (4, 7):
        return value
    if value.startswith("rgb"):
        return value
    if value in CSS_NAMED_COLORS:
        return value
    # url() references — skip
    if value.startswith("url"):
        return ""
    # hex without #?
    hex_re = re.fullmatch(r"[0-9a-f]{3}|[0-9a-f]{6}", value)
    if hex_re:
        return f"#{value}"
    return value if value.isalpha() else ""
