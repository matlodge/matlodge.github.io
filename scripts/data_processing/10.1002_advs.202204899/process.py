#!/usr/bin/env python3
"""
Source information:

title: Varifocal Metalens Using Tunable and Ultralow-loss Dielectrics
doi: 10.1002/advs.202204899
sample_id: Sb2Se3_2
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from compare_samples import compare_samples  # noqa: E402
from validate_tsv import validate_tsv, validate_tsv_text  # noqa: E402

DOI = "10.1002/advs.202204899"
SAMPLE_ID = "Sb2Se3_2"
RAW_FILES = {
    "amorphous": ("SbSe_amo.txt", f"{SAMPLE_ID}_m_amorph.txt"),
    "crystalline": ("SbSe_cry.txt", f"{SAMPLE_ID}_m_cryst.txt"),
}


def is_data_row(line: str) -> bool:
    parts = line.split("\t")
    if len(parts) != 3:
        return False
    for part in parts:
        try:
            float(part.strip())
        except ValueError:
            return False
    return True


def prepare_tsv_lines(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    if not lines:
        raise ValueError(f"{path.name}: file is empty")

    first_line = lines[0]
    if is_data_row(first_line):
        output_lines = [first_line]
    else:
        # Raw files may have a header (for example "nm\tn\tk" or
        # "lambda\tn\tk"). Drop it because headers are not allowed.
        output_lines = []
    output_lines.extend(lines[1:])

    # Remove trailing carriage returns and leave row validation to validate_tsv.
    return [line.rstrip("\r") for line in output_lines]


def validate_content(content: str, source: Path) -> None:
    errors = validate_tsv_text(content)
    if errors:
        details = "; ".join(errors)
        raise ValueError(f"{source.name}: invalid TSV data: {details}")


def process_file(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(f"raw optical file not found: {source}")
    lines = prepare_tsv_lines(source)
    content = "\n".join(lines) + "\n"
    validate_content(content, source)
    destination.write_text(content, encoding="utf-8")


def main() -> int:
    script_dir = Path(__file__).resolve().parent
    raw_dir = script_dir / "raw"
    originally_digitized_dir = script_dir / "originally_digitized"
    data_dir = ROOT / "data"
    try:
        for raw_name, output_name in RAW_FILES.values():
            source = raw_dir / raw_name
            destination = data_dir / output_name
            process_file(source, destination)
            errors = validate_tsv(destination)
            if errors:
                raise ValueError(
                    f"{destination.name}: invalid output TSV: {'; '.join(errors)}"
                )
            print(f"Wrote {destination.relative_to(ROOT)}")

        compare_samples(
            originally_digitized_dir / f"{SAMPLE_ID}_m_amorph.txt",
            originally_digitized_dir / f"{SAMPLE_ID}_m_cryst.txt",
            data_dir / f"{SAMPLE_ID}_m_amorph.txt",
            data_dir / f"{SAMPLE_ID}_m_cryst.txt",
        )
    except (OSError, ValueError) as error:
        print(f"Processing failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
