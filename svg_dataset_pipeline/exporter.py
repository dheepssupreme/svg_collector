"""
exporter.py — Dataset Export Module
Exports SVG dataset records to JSON, CSV, and prints a rich terminal summary.
"""

import csv
import json
import os
from collections import Counter
from typing import Any, Dict, List


# ─── JSON Export ──────────────────────────────────────────────────────────────

def export_json(records: List[Dict[str, Any]], output_path: str) -> None:
    """
    Export dataset records to a pretty-printed JSON array file.

    Args:
        records:     List of metadata+category dicts.
        output_path: Destination file path (will be created/overwritten).
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    sanitised = [_sanitise_record(r) for r in records]
    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(sanitised, fh, indent=2, ensure_ascii=False)
    print(f"  [OK]  JSON exported -> {output_path}  ({len(records)} records)")


# ─── CSV Export ───────────────────────────────────────────────────────────────

def export_csv(records: List[Dict[str, Any]], output_path: str) -> None:
    """
    Export dataset records to a CSV file.
    List/array fields (tags, unique_colors) are joined with '|' separator.

    Args:
        records:     List of metadata+category dicts.
        output_path: Destination file path (will be created/overwritten).
    """
    if not records:
        print("  [WARN]  No records to export.")
        return

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    sanitised = [_sanitise_record(r) for r in records]

    # Gather all possible field names (ordered by first appearance)
    fieldnames: List[str] = []
    seen_fields = set()
    for rec in sanitised:
        for key in rec:
            if key not in seen_fields:
                fieldnames.append(key)
                seen_fields.add(key)

    with open(output_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for rec in sanitised:
            flat = _flatten_record(rec)
            writer.writerow(flat)

    print(f"  [OK]  CSV  exported -> {output_path}  ({len(records)} records)")


# ─── Terminal Summary Report ───────────────────────────────────────────────────

def export_summary_report(records: List[Dict[str, Any]]) -> None:
    """
    Print a rich statistics table to the terminal.

    Sections:
      - Overall totals and status breakdown
      - Per-category breakdown (count + avg complexity)
      - Top 10 most common tags
      - File size stats (min / avg / max)
      - Path count stats (min / avg / max)
    """
    if not records:
        print("\n[Summary] No records to report.\n")
        return

    total = len(records)
    status_counts: Counter = Counter(r.get("validation_status", "unknown") for r in records)
    valid = status_counts.get("valid", 0)
    needs_review = status_counts.get("needs_review", 0)
    invalid = status_counts.get("invalid", 0)

    # ── Header ────────────────────────────────────────────────────────────────
    _separator("=", 60)
    _center("  SVG DATASET PIPELINE -- SUMMARY REPORT  ", 60)
    _separator("=", 60)

    # ── Overall status ────────────────────────────────────────────────────────
    print(f"\n{'Total SVGs processed':<35} {total:>5}")
    print(f"{'  [VALID]  Valid':<35} {valid:>5}  ({_pct(valid, total)})")
    print(f"{'  [REVIEW] Needs review':<35} {needs_review:>5}  ({_pct(needs_review, total)})")
    print(f"{'  [INVAL]  Invalid':<35} {invalid:>5}  ({_pct(invalid, total)})")

    # ── Category breakdown ────────────────────────────────────────────────────
    _separator("-", 60)
    print(f"\n{'CATEGORY BREAKDOWN':}")
    print(f"  {'Category':<20} {'Count':>7}  {'Avg Complexity':>15}")
    print(f"  {'-'*20}  {'-'*7}  {'-'*15}")

    cat_groups: Dict[str, List] = {}
    for r in records:
        cat = r.get("category", "miscellaneous")
        cat_groups.setdefault(cat, []).append(r)

    for cat, group in sorted(cat_groups.items(), key=lambda x: -len(x[1])):
        count = len(group)
        avg_cplx = sum(g.get("complexity_score", 0.0) for g in group) / count
        print(f"  {cat:<20} {count:>7}  {avg_cplx:>14.4f}")

    # ── Top 10 tags ───────────────────────────────────────────────────────────
    _separator("-", 60)
    print(f"\n{'TOP 10 MOST COMMON TAGS'}:")
    all_tags: List[str] = []
    for r in records:
        all_tags.extend(r.get("tags", []))
    tag_counter = Counter(all_tags)
    for rank, (tag, cnt) in enumerate(tag_counter.most_common(10), start=1):
        bar = "#" * min(cnt * 3, 30)
        print(f"  {rank:>2}. {tag:<20} {cnt:>4}  {bar}")

    # ── File size stats ───────────────────────────────────────────────────────
    _separator("-", 60)
    sizes = [r.get("file_size_bytes", 0) for r in records if r.get("file_size_bytes", 0) > 0]
    if sizes:
        print(f"\n{'FILE SIZE (bytes)'}")
        print(f"  Min: {min(sizes):>10,}   Avg: {int(sum(sizes)/len(sizes)):>10,}   Max: {max(sizes):>10,}")

    # ── Path count stats ──────────────────────────────────────────────────────
    paths = [r.get("path_count", 0) for r in records]
    if paths:
        avg_paths = sum(paths) / len(paths)
        print(f"\n{'PATH COUNT'}")
        print(f"  Min: {min(paths):>10}   Avg: {avg_paths:>10.1f}   Max: {max(paths):>10}")

    _separator("=", 60)
    print()


# ─── Internal helpers ─────────────────────────────────────────────────────────

def _sanitise_record(record: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ensure all values are JSON-serialisable and no None values exist.
    Boolean values are kept as booleans; missing keys get safe defaults.
    """
    clean: Dict[str, Any] = {}
    for key, value in record.items():
        if value is None:
            clean[key] = ""
        elif isinstance(value, bool):
            clean[key] = value  # keep as bool for JSON
        elif isinstance(value, (int, float, str, list, dict)):
            clean[key] = value
        else:
            clean[key] = str(value)
    return clean


def _flatten_record(record: Dict[str, Any]) -> Dict[str, Any]:
    """Convert list fields to pipe-separated strings for CSV."""
    flat = {}
    for key, value in record.items():
        if isinstance(value, list):
            flat[key] = "|".join(str(v) for v in value)
        else:
            flat[key] = value
    return flat


def _pct(part: int, total: int) -> str:
    """Format a count as a percentage string."""
    if total == 0:
        return "0.0%"
    return f"{100 * part / total:.1f}%"


def _separator(char: str, width: int) -> None:
    print(char * width)


def _center(text: str, width: int) -> None:
    print(text.center(width))
