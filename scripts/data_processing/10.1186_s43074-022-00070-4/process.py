#!/usr/bin/env python3
"""
Source information:

title: Ultra-compact nonvolatile phase shifter based on electrically reprogrammable transparent phase change materials
doi: 10.1186/s43074-022-00070-4
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from compare_samples import compare_samples  # noqa: E402
from validate_tsv import validate_tsv, validate_tsv_text  # noqa: E402

RAW_FILE = "Sb2Se3_n&k.csv"

SAMPLE_ID = "Sb2Se3_5"
OUTPUT_AMORPH = f"{SAMPLE_ID}_m_amorph.txt"
OUTPUT_CRYST = f"{SAMPLE_ID}_m_cryst.txt"

HEADER_ROWS = 1

PHASES = (
    (OUTPUT_AMORPH, 2, 3, 6, 7),
    (OUTPUT_CRYST, 0, 1, 4, 5),
)


def read_csv_rows(path: Path) -> list[list[str]]:
    if not path.is_file():
        raise FileNotFoundError(f"raw optical file not found: {path}")

    with path.open(encoding="utf-8-sig", newline="") as handle:
        all_rows = list(csv.reader(handle))

    if len(all_rows) <= HEADER_ROWS:
        raise ValueError(f"{path.name}: file contains no data rows")

    data_rows = all_rows[HEADER_ROWS:]
    for row_number, row in enumerate(
        data_rows, start=HEADER_ROWS + 1
    ):
        if len(row) != 8:
            raise ValueError(
                f"{path.name}: row {row_number}: expected 8 CSV columns, "
                f"found {len(row)}"
            )
    return data_rows


def parse_series(
    data_rows: list[list[str]],
    lambda_column: int,
    value_column: int,
    source_name: str,
) -> list[tuple[float, float, str, str]]:
    series: list[tuple[float, float, str, str]] = []
    for row_number, row in enumerate(
        data_rows, start=HEADER_ROWS + 1
    ):
        lambda_text = row[lambda_column].strip()
        value_text = row[value_column].strip()
        if lambda_text == "" and value_text == "":
            continue
        if lambda_text == "" or value_text == "":
            raise ValueError(
                f"{source_name}: row {row_number}: incomplete "
                f"lambda/value pair in columns {lambda_column + 1} and "
                f"{value_column + 1}"
            )
        try:
            wavelength = float(lambda_text)
            value = float(value_text)
        except ValueError as error:
            raise ValueError(
                f"{source_name}: row {row_number}: non-numeric value in "
                f"columns {lambda_column + 1} and {value_column + 1}: "
                f"({lambda_text!r}, {value_text!r})"
            ) from error
        series.append((wavelength, value, lambda_text, value_text))

    if not series:
        raise ValueError(f"{source_name}: no data found in selected columns")
    return sorted(series, key=lambda item: item[0])


def prepare_phase_lines(
    data_rows: list[list[str]],
    n_lambda_column: int,
    n_value_column: int,
    k_lambda_column: int,
    k_value_column: int,
    source_name: str,
) -> list[str]:
    n_series = parse_series(
        data_rows, n_lambda_column, n_value_column, source_name
    )
    k_series = parse_series(
        data_rows, k_lambda_column, k_value_column, source_name
    )
    n_lambdas = np.array([item[0] for item in n_series])
    n_values = np.array([item[1] for item in n_series])

    output_rows: list[tuple[float, str]] = []
    for k_lambda, _k_value, k_lambda_text, k_value_text in k_series:
        n_interpolated = float(np.interp(k_lambda, n_lambdas, n_values))
        output_rows.append(
            (
                k_lambda,
                f"{k_lambda_text}\t{n_interpolated}\t{k_value_text}",
            )
        )

    # Rows where k is missing get the corresponding n wavelength and k = 0.
    for row in data_rows:
        n_lambda_text = row[n_lambda_column].strip()
        n_value_text = row[n_value_column].strip()
        k_lambda_text = row[k_lambda_column].strip()
        k_value_text = row[k_value_column].strip()
        if k_lambda_text or k_value_text:
            continue
        if not (n_lambda_text and n_value_text):
            continue
        output_rows.append(
            (
                float(n_lambda_text),
                f"{n_lambda_text}\t{n_value_text}\t0",
            )
        )

    output_rows.sort(key=lambda item: item[0])
    return [line for _wavelength, line in output_rows]


def validate_content(content: str, source: Path) -> None:
    errors = validate_tsv_text(content)
    if errors:
        details = "; ".join(errors)
        raise ValueError(f"{source.name}: invalid TSV data: {details}")


def main() -> int:
    script_dir = Path(__file__).resolve().parent
    raw_dir = script_dir / "raw"
    originally_digitized_dir = script_dir / "originally_digitized"
    data_dir = ROOT / "data"
    try:
        source = raw_dir / RAW_FILE
        data_rows = read_csv_rows(source)
        for (
            output_name,
            n_lambda_column,
            n_value_column,
            k_lambda_column,
            k_value_column,
        ) in PHASES:
            destination = data_dir / output_name
            lines = prepare_phase_lines(
                data_rows,
                n_lambda_column,
                n_value_column,
                k_lambda_column,
                k_value_column,
                source.name,
            )
            content = "\n".join(lines) + "\n"
            validate_content(content, source)
            destination.write_text(content, encoding="utf-8")
            errors = validate_tsv(destination)
            if errors:
                raise ValueError(
                    f"{destination.name}: invalid output TSV: "
                    f"{'; '.join(errors)}"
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
