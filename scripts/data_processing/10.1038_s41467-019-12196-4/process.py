#!/usr/bin/env python3
"""
Source information:

title: Broadband transparent optical phase change materials for high-performance nonvolatile photonics
doi: 10.1038/s41467-019-12196-4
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

# The third value indicates whether the sample was originally digitized (skip comparison if False).
SAMPLE_AND_SHEET = (
    ("Ge2Sb2Te5_11",   "GST225", False),
    ("Ge2Sb2Se1Te4_1", "GSS1T4", True),
    ("Ge2Sb2Se2Te3_1", "GSS2T3", True),
    ("Ge2Sb2Se3Te2_1", "GSS3T2", True),
    ("Ge2Sb2Se4Te_3",  "GSS4T1", True),
    ("Ge2Sb2Se5_1",    "GSSe225", True),
)

OUTPUT_AMORPH = lambda sample_id: f"{sample_id}_m_amorph.txt"
OUTPUT_CRYST = lambda sample_id: f"{sample_id}_m_cryst.txt"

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
    source: Path,
    sheet_name: str,
    destination_amorph: Path,
    destination_cryst: Path,
) -> None:
    rows = sorted(
        read_xlsx_rows(source, sheet_name), key=lambda row: row[0]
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
        for sample_id, sheet_name, was_digitized in SAMPLE_AND_SHEET:
            destinations = (
                data_dir / OUTPUT_AMORPH(sample_id),
                data_dir / OUTPUT_CRYST(sample_id),
            )
            process_workbook(source, sheet_name, *destinations)
            for destination in destinations:
                errors = validate_tsv(destination)
                if errors:
                    raise ValueError(
                        f"{destination.name}: invalid output TSV: "
                        f"{'; '.join(errors)}"
                    )
                print(f"Wrote {destination.relative_to(ROOT)}")

            if was_digitized:
                compare_samples(
                    originally_digitized_dir / OUTPUT_AMORPH(sample_id),
                    originally_digitized_dir / OUTPUT_CRYST(sample_id),
                    destinations[0],
                    destinations[1],
                    title=sample_id,
                )
    except (OSError, ValueError) as error:
        print(f"Processing failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
