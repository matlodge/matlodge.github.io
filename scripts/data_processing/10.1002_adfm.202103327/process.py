#!/usr/bin/env python3
"""
Source information:

title: Intermediate Phase-Change States with Improved Cycling Durability of Sb2S3 by Femtosecond Multi-Pulse Laser Irradiation
doi: 10.1002/adfm.202103327
"""

from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from compare_samples import compare_samples  # noqa: E402
from validate_tsv import validate_tsv, validate_tsv_text  # noqa: E402

RAW_FILE = "Sb2S3_Optical_Constants.xlsx"

SAMPLE_ID = "Sb2S3_3"
OUTPUT_AMORPH = f"{SAMPLE_ID}_m_amorph.txt"
OUTPUT_CRYST = f"{SAMPLE_ID}_m_cryst.txt"

HEADER_ROWS = 1

def read_xlsx_rows(path: Path) -> list[tuple[float, float, float, float, float]]:
    if not path.is_file():
        raise FileNotFoundError(f"raw optical file not found: {path}")

    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = workbook.active
        rows: list[tuple[float, float, float, float, float]] = []
        for row_number, row in enumerate(
            sheet.iter_rows(min_row=HEADER_ROWS + 1, max_col=5, values_only=True),
            start=HEADER_ROWS + 1,
        ):
            if len(row) != 5 or any(value is None for value in row):
                raise ValueError(
                    f"{path.name}: row {row_number}: expected 5 numeric values"
                )
            try:
                processed_row = tuple(float(value) for value in row)
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"({path.name}, row {row_number}) non-numeric value: {row}"
                ) from error
            rows.append(processed_row)

        if not rows:
            raise ValueError(f"{path.name}: file contains no data rows")
        return rows
    finally:
        workbook.close()


def prepare_tsv_lines(
    rows: list[tuple[float, float, float, float, float]],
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


def process_workbook(
    source: Path, destination_amorph: Path, destination_cryst: Path
) -> None:
    rows = sorted(read_xlsx_rows(source), key=lambda row: row[0])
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
        process_workbook(source, *destinations)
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
