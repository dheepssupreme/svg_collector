# SVG Dataset Builder Pipeline

A production-ready Python pipeline for building **large-scale SVG datasets** intended for AI model training and research.
It automatically collects, validates, extracts metadata, categorises, and exports SVG files into structured ML-ready datasets.

---

## Project Structure

```
svg_dataset_pipeline/
├── main.py              ← CLI entry point (orchestrates full pipeline)
├── extractor.py         ← Metadata extraction (lxml / xml.etree fallback)
├── validator.py         ← SVG validation & integrity checks
├── categorizer.py       ← Rule-based auto-categorisation + tag generation
├── exporter.py          ← JSON / CSV export + terminal summary report
├── sample_svgs/
│   ├── arrow.svg        ← Simple icon (24×24, 2 paths)
│   ├── chart.svg        ← Bar chart with text labels
│   ├── logo.svg         ← Two-colour logo mark
│   ├── illustration.svg ← Complex landscape (gradients, clips, groups)
│   └── animated.svg     ← Animated spinner (animateTransform + animate)
├── output/
│   ├── dataset.json     ← Generated ML-ready JSON array
│   └── dataset.csv      ← Generated flat CSV
└── README.md
```

---

## Installation

Requires **Python 3.9+**.

```bash
pip install lxml tqdm pandas
```

> `pandas` is available as a utility import but the core pipeline uses only
> `lxml`, `tqdm`, and the standard library to maintain portability.

---

## Usage

### Basic run (default: `sample_svgs/` → `output/`, exports both formats)

```bash
python main.py
```

### Full options

```bash
python main.py \
  --input  sample_svgs \   # Input folder (recursive SVG search)
  --output output \        # Output folder for dataset files
  --format both \          # json | csv | both
  --verbose                # Print per-file detail
```

### Examples

```bash
# Process a custom folder and export only JSON
python main.py --input /data/my_svgs --output /data/out --format json

# Verbose mode with CSV only
python main.py --input sample_svgs --format csv --verbose

# Full pipeline with progress bar (default)
python main.py --input sample_svgs --output output --format both
```

---

## Metadata Field Reference

| Field | Type | Description |
|---|---|---|
| `id` | str | Auto-incremented ID, e.g. `svg_00001` |
| `filename` | str | Original filename (with extension) |
| `source` | str | Parent folder name (used as dataset source label) |
| `width` | str | SVG `width` attribute value (may include units) |
| `height` | str | SVG `height` attribute value |
| `viewBox` | str | `viewBox` attribute string, e.g. `"0 0 24 24"` |
| `path_count` | int | Number of `<path>` elements |
| `element_count` | int | Total child elements (all tags) |
| `group_count` | int | Number of `<g>` group elements |
| `transform_count` | int | Elements with a `transform` attribute |
| `has_animation` | bool | `true` if any `<animate>` / `<animateTransform>` found |
| `has_text` | bool | `true` if any `<text>` or `<tspan>` element found |
| `has_gradient` | bool | `true` if `<linearGradient>` or `<radialGradient>` found |
| `has_clip_path` | bool | `true` if `<clipPath>` element found |
| `color_count` | int | Number of unique fill/stroke colour values |
| `unique_colors` | list | Sorted list of unique colour strings found |
| `complexity_score` | float | 0.0–1.0; formula: `paths×0.4 + groups×0.2 + transforms×0.2 + filters×0.2` (normalised to 200) |
| `file_size_bytes` | int | Raw file size in bytes |
| `license` | str | `"unknown"` by default; override as needed |
| `category` | str | Auto-assigned: `icon / animation / infographic / illustration / logo / chart / miscellaneous` |
| `subcategory` | str | More specific label (e.g. `ui-icon`, `brand-identity`) |
| `tags` | list | Auto-generated tags (category, shape, complexity, features, filename tokens) |
| `validation_status` | str | `valid / needs_review / invalid` |
| `validation_errors` | list | Fatal error messages |
| `validation_warnings` | list | Non-fatal warning messages |

---

## Categorisation Logic

| Category | Rule |
|---|---|
| `animation` | Has `<animate>` or `<animateTransform>` *(checked first)* |
| `icon` | Square dimensions + `complexity_score < 0.3` + `path_count < 10` |
| `infographic` | Has `<text>` + `complexity_score > 0.4` |
| `illustration` | `complexity_score > 0.6` |
| `logo` | `color_count ≤ 2` + `path_count < 15` |
| `chart` | `element_count > 5` + no paths + no gradient |
| `miscellaneous` | Default fallback |

---

## Example JSON Output

```json
[
  {
    "id": "svg_00001",
    "filename": "arrow.svg",
    "source": "sample_svgs",
    "width": "24",
    "height": "24",
    "viewBox": "0 0 24 24",
    "path_count": 2,
    "element_count": 2,
    "group_count": 0,
    "transform_count": 0,
    "has_animation": false,
    "has_text": false,
    "has_gradient": false,
    "has_clip_path": false,
    "color_count": 1,
    "unique_colors": ["#1a1a2e"],
    "complexity_score": 0.004,
    "file_size_bytes": 358,
    "license": "unknown",
    "category": "icon",
    "subcategory": "ui-icon",
    "tags": ["icon", "square", "simple", "arrow", "single-path"],
    "validation_status": "valid",
    "validation_errors": [],
    "validation_warnings": []
  }
]
```

---

## Example Terminal Summary Report

```
════════════════════════════════════════════════════════════
        SVG DATASET PIPELINE — SUMMARY REPORT
════════════════════════════════════════════════════════════

Total SVGs processed                     5
  ✅  Valid                              4  (80.0%)
  ⚠️   Needs review                      1  (20.0%)
  ❌  Invalid                            0  (0.0%)

------------------------------------------------------------

CATEGORY BREAKDOWN
  Category               Count  Avg Complexity
  --------------------  -------  ---------------
  animation                   1          0.0230
  icon                        1          0.0040
  illustration                1          0.0740
  logo                        1          0.0060
  miscellaneous               1          0.0290

------------------------------------------------------------

TOP 10 MOST COMMON TAGS
   1. simple                  4  ████████████
   2. square                  3  █████████
   3. icon                    1  ███
   4. arrow                   1  ███
   5. animated                1  ███
   6. animation               1  ███
   7. logo                    1  ███
   8. illustration             1  ███
   9. multi-path              1  ███
  10. gradient                1  ███

FILE SIZE (bytes)
  Min:        358   Avg:      1,245   Max:      3,102

PATH COUNT
  Min:          0   Avg:        4.6   Max:         14

════════════════════════════════════════════════════════════
```

---

## Architecture Overview

```
main.py (CLI)
│
├── validator.py     — XML parse check, <svg> tag, viewBox, file size, unsupported elements
├── extractor.py     — lxml parsing (fallback: stdlib ET), counts all SVG features
├── categorizer.py   — Rule engine → category + subcategory + tags
└── exporter.py      — JSON / CSV writer + terminal stats table
```

---

## Adding More SVGs

Simply drop `.svg` files into any subfolder and point `--input` at it:

```bash
python main.py --input /path/to/my/svg/collection --output output --format both
```

The pipeline will recursively discover all `.svg` files, process them, and export a unified dataset.

---

## License

MIT — free to use, modify, and distribute.

cd svg_dataset_pipeline
python main.py --input sample_svgs --output output --format both --verbose