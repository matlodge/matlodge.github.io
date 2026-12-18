#!/usr/bin/env python3
"""
Source information:

title: Post-Fabrication Nucleation Control for Deterministic Crystallization of Confined Sb2S3 Photonic Structures
doi: 10.1002/adom.72168
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

# This allows having in path the scripts directory for imports
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from validate_tsv import validate_tsv, validate_tsv_text  # noqa: E402

SAMPLE_ID = "Sb2S3_19"
RAW_FILES = {
    "amorphous": ("Sb2S3_n&k_amorphous_Valencia.txt", f"{SAMPLE_ID}_m_amorph.txt"),
    "crystalline": ("Sb2S3_n&k_crystalline_Valencia.txt", f"{SAMPLE_ID}_m_cryst.txt"),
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


    lines = [line.strip() for line in lines]

    # header might have several lines, we must skip them
    output_lines = []
    for index, line in enumerate(lines):
        if is_data_row(line):
            output_lines.append(line)
        else:
            print(f"{path.name}: Skipping line {index + 1}: '{line}'", file=sys.stderr)

    # Remove trailing carriage returns and leave row validation to validate_tsv.
    return output_lines


def validate_content(content: str, source: Path) -> None:
    errors = validate_tsv_text(content)
    if errors:
        details = "; ".join(errors)
        raise ValueError(f"{source.name}: invalid TSV data: {details}")


def process_file(source: Path, destination: Path) -> None:
    print(f"Processing {source.name} -> {destination.relative_to(ROOT)}")
    if not source.is_file():
        raise FileNotFoundError(f"raw optical file not found: {source}")
    lines = prepare_tsv_lines(source)
    content = "\n".join(lines) + "\n"
    validate_content(content, source)
    destination.write_text(content, encoding="utf-8")


def main() -> int:
    script_dir = Path(__file__).resolve().parent
    raw_dir = script_dir / "raw"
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
            print(f"Wrote {destination.relative_to(ROOT)}\n")

    except (OSError, ValueError) as error:
        print(f"Processing failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
