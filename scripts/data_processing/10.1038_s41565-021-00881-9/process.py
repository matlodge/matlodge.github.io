#!/usr/bin/env python3
"""
Source information:

title: Electrically reconfigurable non-volatile metasurface using low-loss optical phase-change material
doi: 10.1038/s41565-021-00881-9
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

RAW_FILE = "Phase Change n&k.xlsx"
RAW_FILE_SHEET = "GSS4T1"

SAMPLE_ID = "Ge2Sb2Se4Te_1"
OUTPUT_AMORPH = f"{SAMPLE_ID}_m_amorph.txt"
OUTPUT_CRYST = f"{SAMPLE_ID}_m_cryst.txt"

HEADER_ROWS = 1

def read_xlsx_rows(
    path: Path, sheet_name: str
) -> list[tuple[float, float, float, float, float]]:
    if not path.is_file():
        raise FileNotFoundError(f"raw optical file not found: {path}")

    required_columns = (0, 1, 2, 4, 5, 6)
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet_name not in workbook.sheetnames:
            raise ValueError(f"{path.name}: sheet {sheet_name!r} not found")
        sheet = workbook[sheet_name]
        rows: list[tuple[float, float, float, float, float]] = []
        for row_number, row in enumerate(
            sheet.iter_rows(min_row=HEADER_ROWS + 1, max_col=7, values_only=True),
            start=HEADER_ROWS + 1,
        ):
            if len(row) != 7 or any(
                row[column] is None for column in required_columns
            ):
                raise ValueError(
                    f"{path.name}: row {row_number}: expected numeric values "
                    "in columns A, B, C, E, F and G"
                )
            raw_values = tuple(row[column] for column in required_columns)
            try:
                (
                    wavelength_amorph,
                    n_amorph,
                    k_amorph,
                    wavelength_cryst,
                    n_cryst,
                    k_cryst,
                ) = (float(value) for value in raw_values)
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"({path.name}, row {row_number}) non-numeric value: "
                    f"{raw_values}"
                ) from error
            if wavelength_amorph != wavelength_cryst:
                raise ValueError(
                    f"{path.name}: row {row_number}: wavelength mismatch "
                    f"between columns A ({wavelength_amorph}) and "
                    f"E ({wavelength_cryst})"
                )
            # Tiny negative extinction coefficients are numerical noise and
            # must be clamped because optical k values must be non-negative.
            if k_amorph < 0:
                k_amorph = 0.0
            if k_cryst < 0:
                k_cryst = 0.0
            rows.append(
                (wavelength_amorph, n_amorph, k_amorph, n_cryst, k_cryst)
            )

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
    rows = sorted(
        read_xlsx_rows(source, RAW_FILE_SHEET), key=lambda row: row[0]
    )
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
