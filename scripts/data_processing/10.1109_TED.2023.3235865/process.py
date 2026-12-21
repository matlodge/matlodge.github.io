#!/usr/bin/env python3
"""
Source information:

title: Proposal of Low-Loss Non-Volatile Mid-Infrared Optical Phase Shifter Based on Ge2Sb2Te3S2
doi: 10.1109/TED.2023.3235865
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from compare_samples import compare_samples  # noqa: E402
from validate_tsv import validate_tsv, validate_tsv_text  # noqa: E402

RAW_FILE = "nk_GSTS.csv"

SAMPLE_ID = "Ge2Sb2Te3S2_1"
OUTPUT_AMORPH = f"{SAMPLE_ID}_m_amorph.txt"
OUTPUT_CRYST = f"{SAMPLE_ID}_m_cryst.txt"

HEADER_ROWS = 1


def read_csv_rows(path: Path) -> list[tuple[str, str, str, str, str]]:
    if not path.is_file():
        raise FileNotFoundError(f"raw optical file not found: {path}")

    rows: list[tuple[str, str, str, str, str]] = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row_number, row in enumerate(csv.reader(handle), start=1):
            if row_number <= HEADER_ROWS:
                continue
            if len(row) != 5 or any(cell.strip() == "" for cell in row):
                raise ValueError(
                    f"{path.name}: row {row_number}: expected 5 numeric values"
                )
            values = tuple(cell.strip() for cell in row)
            try:
                for value in values:
                    float(value)
            except ValueError as error:
                raise ValueError(
                    f"({path.name}, row {row_number}) non-numeric value: {row}"
                ) from error
            rows.append(values)

    if not rows:
        raise ValueError(f"{path.name}: file contains no data rows")
    return rows


def prepare_tsv_lines(
    rows: list[tuple[str, str, str, str, str]],
    n_column: int,
    k_column: int,
) -> list[str]:
    lines: list[str] = []
    for row in rows:
        wavelength = row[0]
        n = row[n_column]
        k = row[k_column]
        lines.append(f"{wavelength}\t{n}\t{k}")
    return lines


def validate_content(content: str, source: Path) -> None:
    errors = validate_tsv_text(content)
    if errors:
        details = "; ".join(errors)
        raise ValueError(f"{source.name}: invalid TSV data: {details}")


def process_csv(
    source: Path, destination_amorph: Path, destination_cryst: Path
) -> None:
    rows = sorted(read_csv_rows(source), key=lambda row: float(row[0]))
    phases = (
        (destination_amorph, 1, 2),
        (destination_cryst, 3, 4),
    )
    for destination, n_column, k_column in phases:
        lines = prepare_tsv_lines(rows, n_column, k_column)
        content = "\n".join(lines) + "\n"
        validate_content(content, source)
        destination.write_text(content, encoding="utf-8")


def main() -> int:
    script_dir = Path(__file__).resolve().parent
    raw_dir = script_dir / "raw"
    originally_digitized_dir = script_dir / "originally_digitized"
    data_dir = ROOT / "data"
    try:
        source = raw_dir / RAW_FILE
        destinations = (data_dir / OUTPUT_AMORPH, data_dir / OUTPUT_CRYST)
        process_csv(source, *destinations)
        for destination in destinations:
            errors = validate_tsv(destination)
            if errors:
                raise ValueError(
                    f"{destination.name}: invalid output TSV: {'; '.join(errors)}"
                )
            print(f"Wrote {destination.relative_to(ROOT)}")

        compare_samples(
            originally_digitized_dir / OUTPUT_AMORPH,
            originally_digitized_dir / OUTPUT_CRYST,
            data_dir / OUTPUT_AMORPH,
            data_dir / OUTPUT_CRYST,
        )
    except (OSError, ValueError) as error:
        print(f"Processing failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
