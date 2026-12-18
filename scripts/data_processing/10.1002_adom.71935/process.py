#!/usr/bin/env python3
"""
Source information:

title: Linear and Nonlinear Optical Tuning With Sb2S3-Based Metasurfaces
doi: 10.1002/adom.71935
sample_id: Sb2S3_18
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from validate_tsv import validate_tsv, validate_tsv_text  # noqa: E402

SAMPLE_ID = "Sb2S3_18"

RAW_AMORPH = ("n_aSBS.txt", "k_aSBS.txt")
OUTPUT_AMORPH = f"{SAMPLE_ID}_m_amorph.txt"

RAW_CRYST = ("n_cSBS.txt", "k_cSBS.txt")
OUTPUT_CRYST = f"{SAMPLE_ID}_m_cryst.txt"

RAW_FILES = (
    (RAW_AMORPH, OUTPUT_AMORPH),
    (RAW_CRYST, OUTPUT_CRYST),
)


def is_two_column_data_row(line: str) -> bool:
    parts = line.split("\t")
    if len(parts) != 2:
        return False
    for part in parts:
        value = part.strip()
        if value == "":
            return False
        try:
            number = float(value)
        except ValueError:
            return False
        if not math.isfinite(number):
            return False
    return True


def read_two_column_file(path: Path) -> list[tuple[str, str]]:
    if not path.is_file():
        raise FileNotFoundError(f"raw optical file not found: {path}")

    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    if not lines:
        raise ValueError(f"{path.name}: file is empty")

    # Raw files may have a header (for example "nm\tn"). Drop it because the
    # combined output must only contain data rows.
    if not is_two_column_data_row(lines[0]):
        lines = lines[1:]

    rows: list[tuple[str, str]] = []
    for line_number, line in enumerate(lines, start=2):
        parts = line.split("\t")
        if len(parts) != 2:
            raise ValueError(
                f"{path.name}: line {line_number}: expected 2 tab-separated columns"
            )
        rows.append((parts[0].strip(), parts[1].strip()))

    if not rows:
        raise ValueError(f"{path.name}: file contains no data rows")
    return rows


def combine_phase(n_path: Path, k_path: Path, source_label: str) -> str:
    n_rows = read_two_column_file(n_path)
    k_rows = read_two_column_file(k_path)
    if len(n_rows) != len(k_rows):
        raise ValueError(
            f"{source_label}: {n_path.name} has {len(n_rows)} rows but "
            f"{k_path.name} has {len(k_rows)} rows"
        )

    lines: list[str] = []
    for index, ((n_lambda, n_value), (k_lambda, k_value)) in enumerate(
        zip(n_rows, k_rows), start=1
    ):
        if float(n_lambda) != float(k_lambda):
            raise ValueError(
                f"{source_label}: row {index}: wavelength mismatch between "
                f"{n_path.name} ({n_lambda}) and {k_path.name} ({k_lambda})"
            )
        lines.append(f"{n_lambda}\t{n_value}\t{k_value}")

    return "\n".join(lines) + "\n"


def validate_content(content: str, source: Path) -> None:
    errors = validate_tsv_text(content)
    if errors:
        details = "; ".join(errors)
        raise ValueError(f"{source.name}: invalid TSV data: {details}")


def process_phase(
    raw_names: tuple[str, str], output_name: str, raw_dir: Path, data_dir: Path
) -> Path:
    n_path = raw_dir / raw_names[0]
    k_path = raw_dir / raw_names[1]
    destination = data_dir / output_name
    content = combine_phase(n_path, k_path, output_name)
    validate_content(content, destination)
    destination.write_text(content, encoding="utf-8")
    return destination


def main() -> int:
    script_dir = Path(__file__).resolve().parent
    raw_dir = script_dir / "raw"
    data_dir = ROOT / "data"
    try:
        for raw_names, output_name in RAW_FILES:
            destination = process_phase(raw_names, output_name, raw_dir, data_dir)
            errors = validate_tsv(destination)
            if errors:
                raise ValueError(
                    f"{destination.name}: invalid output TSV: {'; '.join(errors)}"
                )
            print(f"Wrote {destination.relative_to(ROOT)}")

    except (OSError, ValueError) as error:
        print(f"Processing failed: {error}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
