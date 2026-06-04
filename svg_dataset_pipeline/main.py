"""
main.py — SVG Dataset Builder Pipeline — CLI Entry Point

Orchestrates the full pipeline:
  collect → validate → extract metadata → categorize → export

Usage:
    python main.py --input sample_svgs --output output --format both --verbose
"""

import argparse
import os
import sys
import time
from typing import Any, Dict, List

# ── Graceful tqdm fallback ─────────────────────────────────────────────────────
try:
    from tqdm import tqdm  # type: ignore
except ImportError:
    # Minimal drop-in replacement so the script still runs without tqdm
    def tqdm(iterable=None, **kwargs):  # type: ignore
        print("  [hint] Install tqdm for progress bars: pip install tqdm")
        return iterable or []

# ── Pipeline modules ──────────────────────────────────────────────────────────
from validator import validate_svg
from extractor import extract_metadata, reset_counter
from categorizer import categorize_svg
from exporter import export_json, export_csv, export_summary_report


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _collect_svg_files(input_folder: str) -> List[str]:
    """
    Recursively collect all .svg files under input_folder.

    Args:
        input_folder: Root directory to search.

    Returns:
        Sorted list of absolute SVG file paths.
    """
    svg_files: List[str] = []
    for dirpath, _, filenames in os.walk(input_folder):
        for fname in filenames:
            if fname.lower().endswith(".svg"):
                svg_files.append(os.path.join(dirpath, fname))
    return sorted(svg_files)


def _build_record(
    filepath: str,
    validation: Dict[str, Any],
    verbose: bool,
) -> Dict[str, Any]:
    """
    Run extraction + categorization for one file and return a merged record.

    Args:
        filepath:   Path to the SVG file.
        validation: Result dict from validate_svg().
        verbose:    If True, print per-file detail to stdout.

    Returns:
        A single flat dict ready for export.
    """
    # Extraction
    try:
        metadata = extract_metadata(filepath)
    except Exception as exc:
        if verbose:
            print(f"    [extractor] ERROR on {os.path.basename(filepath)}: {exc}")
        metadata = {"filename": os.path.basename(filepath)}

    # Categorization
    try:
        category, subcategory, tags = categorize_svg(metadata)
    except Exception as exc:
        if verbose:
            print(f"    [categorizer] ERROR on {os.path.basename(filepath)}: {exc}")
        category, subcategory, tags = "miscellaneous", "general", []

    # Merge everything into one record
    record: Dict[str, Any] = {
        **metadata,
        "category": category,
        "subcategory": subcategory,
        "tags": tags,
        "validation_status": validation.get("status", "unknown"),
        "validation_errors": validation.get("errors", []),
        "validation_warnings": validation.get("warnings", []),
    }
    return record


def _print_verbose(filepath: str, record: Dict[str, Any]) -> None:
    """Print a compact per-file summary in verbose mode."""
    status_icon = {
        "valid": "[OK] ",
        "needs_review": "[!]  ",
        "invalid": "[ERR]",
    }.get(record.get("validation_status", ""), "[?]  ")

    print(
        f"    {status_icon}  {record.get('filename', '?'):<30} "
        f"cat={record.get('category', '?'):<15} "
        f"paths={record.get('path_count', 0):>3}  "
        f"cplx={record.get('complexity_score', 0.0):.3f}"
    )
    for err in record.get("validation_errors", []):
        print(f"         [E] {err}")
    for warn in record.get("validation_warnings", []):
        print(f"         [W] {warn}")



# ─── Main pipeline ────────────────────────────────────────────────────────────

def run_pipeline(
    input_folder: str,
    output_folder: str,
    fmt: str,
    verbose: bool,
) -> None:
    """
    Execute the full SVG dataset pipeline.

    Args:
        input_folder:  Directory containing SVG files to process.
        output_folder: Directory for output files.
        fmt:           Export format: 'json' | 'csv' | 'both'.
        verbose:       Print per-file details if True.
    """
    start_time = time.time()

    # ── Step 1: Collect ───────────────────────────────────────────────────────
    print(f"\n[SCAN]  Scanning: {os.path.abspath(input_folder)}")
    svg_files = _collect_svg_files(input_folder)
    if not svg_files:
        print("  [WARN]  No SVG files found. Exiting.\n")
        sys.exit(0)
    print(f"  Found {len(svg_files)} SVG file(s).\n")

    # Reset the global ID counter for reproducible runs
    reset_counter()

    records: List[Dict[str, Any]] = []

    # ── Step 2–4: Validate → Extract → Categorize ─────────────────────────────
    print("[RUN]   Processing files ...")
    for filepath in tqdm(
        svg_files,
        desc="  Pipeline",
        unit="file",
        ncols=72,
    ):
        if verbose:
            print(f"\n  >> {os.path.basename(filepath)}")

        # Validate
        try:
            validation = validate_svg(filepath)
        except Exception as exc:
            validation = {
                "status": "invalid",
                "errors": [str(exc)],
                "warnings": [],
            }

        # Build full record (extract + categorize)
        record = _build_record(filepath, validation, verbose)

        if verbose:
            _print_verbose(filepath, record)

        records.append(record)

    # ── Step 5: Export ────────────────────────────────────────────────────────
    os.makedirs(output_folder, exist_ok=True)
    print(f"\n[OUT]   Exporting to: {os.path.abspath(output_folder)}")

    if fmt in ("json", "both"):
        export_json(records, os.path.join(output_folder, "dataset.json"))

    if fmt in ("csv", "both"):
        export_csv(records, os.path.join(output_folder, "dataset.csv"))

    # ── Step 6: Summary report ────────────────────────────────────────────────
    elapsed = time.time() - start_time
    print(f"\n[DONE]  Completed in {elapsed:.2f}s\n")
    export_summary_report(records)


# ─── CLI entry point ──────────────────────────────────────────────────────────

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="svg_dataset_pipeline",
        description=(
            "SVG Dataset Builder Pipeline\n"
            "Collect, validate, extract metadata, categorize, and export SVGs\n"
            "as a structured dataset for AI model training.\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--input",
        default="sample_svgs",
        metavar="FOLDER",
        help="Input folder containing SVG files (default: sample_svgs)",
    )
    parser.add_argument(
        "--output",
        default="output",
        metavar="FOLDER",
        help="Output folder for dataset files (default: output)",
    )
    parser.add_argument(
        "--format",
        choices=["json", "csv", "both"],
        default="both",
        metavar="FORMAT",
        help="Export format: json | csv | both  (default: both)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print per-file validation and extraction details",
    )
    return parser


if __name__ == "__main__":
    parser = _build_parser()
    args = parser.parse_args()

    if not os.path.isdir(args.input):
        parser.error(f"Input folder not found: {args.input!r}")

    run_pipeline(
        input_folder=args.input,
        output_folder=args.output,
        fmt=args.format,
        verbose=args.verbose,
    )
