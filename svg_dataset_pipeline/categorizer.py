"""
categorizer.py — SVG Auto-Categorization Module
Assigns category, subcategory, and tags to an SVG based on its extracted metadata.
"""

from typing import Dict, Any, List, Tuple

# ─── Category constants ────────────────────────────────────────────────────────
CAT_ICON = "icon"
CAT_ANIMATION = "animation"
CAT_INFOGRAPHIC = "infographic"
CAT_ILLUSTRATION = "illustration"
CAT_LOGO = "logo"
CAT_CHART = "chart"
CAT_MISC = "miscellaneous"

# Subcategory mapping
_SUBCATEGORY_MAP: Dict[str, str] = {
    CAT_ICON: "ui-icon",
    CAT_ANIMATION: "motion-graphic",
    CAT_INFOGRAPHIC: "data-visualization",
    CAT_ILLUSTRATION: "vector-art",
    CAT_LOGO: "brand-identity",
    CAT_CHART: "data-chart",
    CAT_MISC: "general",
}

# Complexity buckets
_SIMPLE_THRESHOLD = 0.2
_MEDIUM_THRESHOLD = 0.5


def categorize_svg(metadata: Dict[str, Any]) -> Tuple[str, str, List[str]]:
    """
    Determine the category, subcategory, and auto-generated tags for an SVG.

    Args:
        metadata: The metadata dict returned by extractor.extract_metadata().

    Returns:
        Tuple of (category, subcategory, tags).
    """
    category = _determine_category(metadata)
    subcategory = _SUBCATEGORY_MAP.get(category, "general")
    tags = _generate_tags(metadata, category)
    return category, subcategory, tags


# ─── Internal helpers ─────────────────────────────────────────────────────────

def _parse_dimension(value: str) -> float:
    """
    Parse a dimension string (e.g. '24', '24px', '24.5') to float.
    Returns 0.0 on failure.
    """
    if not value:
        return 0.0
    # Strip common units
    for unit in ("px", "pt", "em", "rem", "vh", "vw", "%", "cm", "mm", "in"):
        value = value.replace(unit, "")
    try:
        return float(value.strip())
    except (ValueError, TypeError):
        return 0.0


def _is_square(metadata: Dict[str, Any]) -> bool:
    """Return True if width == height (numeric comparison)."""
    w = _parse_dimension(str(metadata.get("width", "")))
    h = _parse_dimension(str(metadata.get("height", "")))
    if w > 0 and h > 0:
        return abs(w - h) < 0.5
    # Fallback: try viewBox
    vb = str(metadata.get("viewBox", ""))
    parts = vb.replace(",", " ").split()
    if len(parts) == 4:
        try:
            vw, vh = float(parts[2]), float(parts[3])
            return abs(vw - vh) < 0.5
        except (ValueError, IndexError):
            pass
    return False


def _aspect_ratio(metadata: Dict[str, Any]) -> str:
    """Return 'square', 'wide', or 'tall' based on dimensions."""
    w = _parse_dimension(str(metadata.get("width", "")))
    h = _parse_dimension(str(metadata.get("height", "")))
    if w == 0 or h == 0:
        vb = str(metadata.get("viewBox", ""))
        parts = vb.replace(",", " ").split()
        if len(parts) == 4:
            try:
                w, h = float(parts[2]), float(parts[3])
            except (ValueError, IndexError):
                pass
    if w == 0 or h == 0:
        return "square"
    ratio = w / h
    if ratio > 1.2:
        return "wide"
    if ratio < 0.8:
        return "tall"
    return "square"


def _complexity_label(score: float) -> str:
    """Map a 0.0–1.0 complexity score to a human-readable label."""
    if score < _SIMPLE_THRESHOLD:
        return "simple"
    if score < _MEDIUM_THRESHOLD:
        return "medium"
    return "complex"


def _determine_category(metadata: Dict[str, Any]) -> str:
    """
    Rule-based category assignment.  Order of rules matters — first match wins.
    """
    path_count: int = metadata.get("path_count", 0)
    complexity: float = metadata.get("complexity_score", 0.0)
    has_animation: bool = bool(metadata.get("has_animation", False))
    has_text: bool = bool(metadata.get("has_text", False))
    has_gradient: bool = bool(metadata.get("has_gradient", False))
    color_count: int = metadata.get("color_count", 0)
    element_count: int = metadata.get("element_count", 0)
    group_count: int = metadata.get("group_count", 0)
    filename: str = metadata.get("filename", "").lower()

    # ── Rule 1: animation ──────────────────────────────────────────────────
    if has_animation:
        return CAT_ANIMATION

    # ── Rule 2: icon (small, square, simple) ──────────────────────────────
    if _is_square(metadata) and complexity < 0.3 and path_count < 10:
        return CAT_ICON

    # ── Rule 3: infographic (text + moderate complexity) ──────────────────
    if has_text and complexity > 0.4:
        return CAT_INFOGRAPHIC

    # ── Rule 4: illustration (very complex) ───────────────────────────────
    if complexity > 0.6:
        return CAT_ILLUSTRATION

    # ── Rule 5: logo (few colors, simple shape) ────────────────────────────
    if color_count <= 2 and path_count < 15:
        return CAT_LOGO

    # ── Rule 6: chart (repetitive rects or circles) ────────────────────────
    # Heuristic: if element_count is relatively high vs path_count and
    # complexity is moderate, likely a chart
    if element_count > 5 and path_count == 0 and not has_gradient:
        return CAT_CHART

    # Filename keyword hints
    name_hints = {
        "chart": CAT_CHART,
        "graph": CAT_CHART,
        "bar": CAT_CHART,
        "pie": CAT_CHART,
        "logo": CAT_LOGO,
        "icon": CAT_ICON,
        "arrow": CAT_ICON,
        "anim": CAT_ANIMATION,
        "illust": CAT_ILLUSTRATION,
        "info": CAT_INFOGRAPHIC,
    }
    for kw, cat in name_hints.items():
        if kw in filename:
            return cat

    return CAT_MISC


def _generate_tags(metadata: Dict[str, Any], category: str) -> List[str]:
    """
    Auto-generate a deduplicated list of descriptive tags.
    """
    tags: List[str] = []

    # Category tag
    tags.append(category)

    # Aspect ratio
    tags.append(_aspect_ratio(metadata))

    # Complexity
    tags.append(_complexity_label(metadata.get("complexity_score", 0.0)))

    # Feature tags
    if metadata.get("has_animation"):
        tags.append("animated")
    if metadata.get("has_text"):
        tags.append("has-text")
    if metadata.get("has_gradient"):
        tags.append("gradient")
    if metadata.get("has_clip_path"):
        tags.append("clipping")

    # Filename-derived keywords (strip extension, tokenise)
    filename = metadata.get("filename", "")
    stem = filename.rsplit(".", 1)[0].lower()
    for token in re.split(r"[\s_\-]+", stem):
        if len(token) > 2 and token not in tags:
            tags.append(token)

    # Path density label
    path_count: int = metadata.get("path_count", 0)
    if path_count == 0:
        tags.append("no-paths")
    elif path_count == 1:
        tags.append("single-path")
    elif path_count < 5:
        tags.append("few-paths")
    else:
        tags.append("multi-path")

    # Deduplicate while preserving order
    seen = set()
    unique_tags: List[str] = []
    for t in tags:
        if t not in seen:
            seen.add(t)
            unique_tags.append(t)

    return unique_tags


import re  # noqa: E402  (moved import to avoid linting issues with forward reference)
