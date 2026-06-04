"""
validator.py — SVG Validation Module
Validates SVG files for well-formedness, required attributes, and content integrity.
"""

import os
import xml.etree.ElementTree as ET
from typing import Dict, List, Any

# SVG namespace
SVG_NS = "http://www.w3.org/2000/svg"

# Tags considered "unsupported" for web/AI rendering
UNSUPPORTED_ELEMENTS = {"foreignObject", "script", "iframe", "embed"}

# File size threshold for needs_review (500 KB)
SIZE_THRESHOLD_BYTES = 500 * 1024  # 500 KB


def validate_svg(filepath: str) -> Dict[str, Any]:
    """
    Validate a single SVG file and return a validation result dict.

    Args:
        filepath: Absolute or relative path to the SVG file.

    Returns:
        dict with keys:
            - status (str): 'valid' | 'needs_review' | 'invalid'
            - errors (List[str]): Fatal issues that make the file invalid.
            - warnings (List[str]): Non-fatal issues that need review.
    """
    errors: List[str] = []
    warnings: List[str] = []

    # ── 1. File existence & non-empty ────────────────────────────────────
    if not os.path.isfile(filepath):
        errors.append(f"File not found: {filepath}")
        return _result("invalid", errors, warnings)

    file_size = os.path.getsize(filepath)
    if file_size == 0:
        errors.append("File is empty (0 bytes).")
        return _result("invalid", errors, warnings)

    # ── 2. File size warning ─────────────────────────────────────────────
    if file_size > SIZE_THRESHOLD_BYTES:
        warnings.append(
            f"File size {file_size / 1024:.1f} KB exceeds 500 KB threshold."
        )

    # ── 3. XML well-formedness ───────────────────────────────────────────
    try:
        with open(filepath, "r", encoding="utf-8", errors="replace") as fh:
            raw = fh.read()
    except OSError as exc:
        errors.append(f"Cannot read file: {exc}")
        return _result("invalid", errors, warnings)

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        errors.append(f"XML parse error: {exc}")
        return _result("invalid", errors, warnings)

    # ── 4. Root tag must be <svg> ────────────────────────────────────────
    local_tag = root.tag.split("}")[-1] if "}" in root.tag else root.tag
    if local_tag.lower() != "svg":
        errors.append(
            f"Root element is <{local_tag}>, expected <svg>."
        )
        return _result("invalid", errors, warnings)

    # ── 5. viewBox attribute ─────────────────────────────────────────────
    view_box = root.get("viewBox") or root.get("viewbox")
    if not view_box:
        warnings.append(
            "Missing 'viewBox' attribute on <svg> root element."
        )

    # ── 6. Unsupported elements ───────────────────────────────────────────
    all_tags = {
        (el.tag.split("}")[-1] if "}" in el.tag else el.tag)
        for el in root.iter()
    }
    found_unsupported = all_tags & UNSUPPORTED_ELEMENTS
    if found_unsupported:
        warnings.append(
            f"Contains unsupported element(s): {', '.join(sorted(found_unsupported))}."
        )

    # ── 7. Determine final status ─────────────────────────────────────────
    if errors:
        return _result("invalid", errors, warnings)
    if warnings:
        return _result("needs_review", errors, warnings)
    return _result("valid", errors, warnings)


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _result(
    status: str,
    errors: List[str],
    warnings: List[str],
) -> Dict[str, Any]:
    """Build a standardised validation result dict."""
    return {"status": status, "errors": errors, "warnings": warnings}
