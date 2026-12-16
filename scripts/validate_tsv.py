#!/usr/bin/env python3
"""Validate Matlodge optical TSV files.

An optical data file must be a UTF-8 tab-separated file with exactly three
columns: wavelength in nm (``lambda``), refractive index ``n`` and extinction
coefficient ``k``. All three values are mandatory and must be finite real
numbers; ``lambda > 0``, ``n > 0`` and ``k >= 0``. A header row is optional, but when
present it must name the three columns ``lambda``, ``n`` and ``k``.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path
from typing import Iterable

EXPECTED_COLUMNS = ("lambda", "n", "k")
NUMBER_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")


def validate_tsv(path: Path | str) -> list[str]:
    """Return a list of validation errors; an empty list means the file is valid."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as error:
        return [f"cannot read file: {error}"]
    except UnicodeDecodeError as error:
        return [f"cannot decode file as UTF-8: {error}"]

    errors: list[str] = []
    lines = text.splitlines()
    data_rows = 0
    header_seen = False

    for line_number, line in enumerate(lines, start=1):
        if line == "" or not line.strip():
            errors.append(f"line {line_number}: blank line is not allowed")
            continue

        parts = line.split("\t")
        if len(parts) != len(EXPECTED_COLUMNS):
            errors.append(
                f"line {line_number}: expected {len(EXPECTED_COLUMNS)} "
                f"tab-separated columns, found {len(parts)}"
            )
            continue

        values = [part.strip() for part in parts]
        if values[0].lower() == "lambda":
            if header_seen or data_rows:
                errors.append(f"line {line_number}: unexpected header row")
                continue
            header_seen = True
            if [value.lower() for value in values] != list(EXPECTED_COLUMNS):
                errors.append(
                    f"line {line_number}: header must be 'lambda\\tn\\tk'"
                )
            continue

        numbers: list[float] = []
        for column, value in zip(EXPECTED_COLUMNS, values):
            if value == "":
                errors.append(f"line {line_number}: missing value for {column}")
                continue
            if not NUMBER_RE.fullmatch(value):
                errors.append(
                    f"line {line_number}: {column} value {value!r} is not a real number"
                )
                continue
            number = float(value)
            if not math.isfinite(number):
                errors.append(
                    f"line {line_number}: {column} value {value!r} is not finite"
                )
                continue
            numbers.append(number)

        if len(numbers) != len(EXPECTED_COLUMNS):
            continue
        if numbers[0] <= 0:
            errors.append(
                f"line {line_number}: lambda value {values[0]!r} must be positive"
            )
        if numbers[1] <= 0:
            errors.append(
                f"line {line_number}: n value {values[1]!r} must be positive"
            )
        if numbers[2] < 0:
            errors.append(
                f"line {line_number}: k value {values[2]!r} must be non-negative"
            )
        if numbers[0] <= 0 or numbers[1] <= 0 or numbers[2] < 0:
            continue
        data_rows += 1

    if data_rows == 0:
        errors.append("file contains no data rows")
    return errors


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate an optical TSV file (lambda, n, k columns)."
    )
    parser.add_argument("path", type=Path, help="path to the TSV file")
    args = parser.parse_args(argv)

    errors = validate_tsv(args.path)
    if errors:
        for error in errors:
            print(f"{args.path}: {error}", file=sys.stderr)
        return 1
    print(f"{args.path}: valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
