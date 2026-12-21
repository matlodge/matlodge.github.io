#!/usr/bin/env python3
"""Compare digitized and real optical data for two samples.

The comparison function loads the amorphous and crystalline TSV files of the
digitized and real versions of a sample and creates a 2x2 plot: refractive
index ``n`` and extinction coefficient ``k`` for each phase. Each panel shows
the real data, the digitized data and their delta interpolated onto a common
wavelength grid.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure
from matplotlib.axes import Axes

from validate_tsv import validate_tsv


def load_optical_tsv(path: Path | str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Load and validate an optical TSV file, returning lambda, n and k arrays."""
    path = Path(path)
    errors = validate_tsv(path)
    if errors:
        raise ValueError(f"{path}: invalid TSV data: {'; '.join(errors)}")
    data = np.loadtxt(path, delimiter="\t", dtype=float, ndmin=2)
    return data[:, 0], data[:, 1], data[:, 2]


def common_delta(
    digitized: tuple[np.ndarray, np.ndarray],
    real: tuple[np.ndarray, np.ndarray],
) -> tuple[np.ndarray, np.ndarray]:
    """Interpolate digitized and real values onto their overlapping range."""
    digitized_x, digitized_y = digitized
    real_x, real_y = real
    low = max(float(digitized_x.min()), float(real_x.min()))
    high = min(float(digitized_x.max()), float(real_x.max()))
    if low > high:
        return np.array([]), np.array([])

    grid = np.unique(
        np.concatenate(
            [
                digitized_x[(digitized_x >= low) & (digitized_x <= high)],
                real_x[(real_x >= low) & (real_x <= high)],
            ]
        )
    )
    digitized_values = np.interp(grid, digitized_x, digitized_y)
    real_values = np.interp(grid, real_x, real_y)
    return grid, digitized_values - real_values


def _plot_panel(
    ax: Axes,
    title: str,
    digitized: tuple[np.ndarray, np.ndarray],
    real: tuple[np.ndarray, np.ndarray],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    digitized_x, digitized_y = digitized
    real_x, real_y = real
    grid, delta = common_delta(digitized, real)
    real_on_grid = (
        np.interp(grid, real_x, real_y) if grid.size > 0 else np.array([])
    )

    ax.plot(real_x, real_y, label="Real", color="#1f77b4")
    ax.plot(digitized_x, digitized_y, label="Digitized", color="#d62728")
    if grid.size > 0:
        ax.plot(grid, delta, label="Delta (digitized - real)", color="#2ca02c")
    else:
        ax.plot([], [], label="Delta (digitized - real)", color="#2ca02c")

    ax.axhline(0, color="black", linewidth=0.8, zorder=1)
    y_low, y_high = ax.get_ylim()
    y_span = y_high - y_low
    if y_span <= 0:
        y_span = max(abs(y_high), 1.0)
    ax.set_ylim(bottom=min(y_low, -0.05 * y_span))

    ax.set_title(title)
    ax.set_xlabel("Wavelength (nm)")
    ax.grid(True, alpha=0.3)
    ax.tick_params(
        axis="both", which="major", labelsize=14, length=6, width=1.2
    )
    ax.legend(fontsize="small")
    return grid, delta, real_on_grid


def _sample_id_from_path(path: Path | str) -> str:
    name = Path(path).name
    for suffix in ("_m_amorph.txt", "_m_cryst.txt"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return Path(path).stem


def compare_samples(
    digitized_amorph: Path | str,
    digitized_cryst: Path | str,
    real_amorph: Path | str,
    real_cryst: Path | str,
    *,
    title: str | None = None,
    show: bool = True,
    save_path: Path | str | None = None,
) -> tuple[Figure, list[list[Axes]]]:
    """Create a 2x2 comparison of digitized and real n/k data for both phases."""
    if title is None:
        title = _sample_id_from_path(real_amorph)
    dig_am_x, dig_am_n, dig_am_k = load_optical_tsv(digitized_amorph)
    dig_cr_x, dig_cr_n, dig_cr_k = load_optical_tsv(digitized_cryst)
    real_am_x, real_am_n, real_am_k = load_optical_tsv(real_amorph)
    real_cr_x, real_cr_n, real_cr_k = load_optical_tsv(real_cryst)

    fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
    panels = [
        (
            axes[0, 0],
            "n (amorphous)",
            (dig_am_x, dig_am_n),
            (real_am_x, real_am_n),
        ),
        (
            axes[0, 1],
            "k (amorphous)",
            (dig_am_x, dig_am_k),
            (real_am_x, real_am_k),
        ),
        (
            axes[1, 0],
            "n (crystalline)",
            (dig_cr_x, dig_cr_n),
            (real_cr_x, real_cr_n),
        ),
        (
            axes[1, 1],
            "k (crystalline)",
            (dig_cr_x, dig_cr_k),
            (real_cr_x, real_cr_k),
        ),
    ]
    for ax, panel_title, digitized, real in panels:
        grid, delta, real_on_grid = _plot_panel(
            ax, panel_title, digitized, real
        )
        if delta.size == 0:
            print(
                f"{panel_title}: no overlapping wavelength range; "
                "delta unavailable"
            )
            continue
        absolute_delta = np.abs(delta)
        mean_abs = absolute_delta.mean()
        max_abs = absolute_delta.max()
        scale = float(np.mean(np.abs(real_on_grid)))
        if scale > 0:
            percentage_note = (
                f" (relative to mean |real|: mean {mean_abs / scale * 100:.4g}%, "
                f"max {max_abs / scale * 100:.4g}%)"
            )
        else:
            percentage_note = " (percentages unavailable: mean |real| is 0)"
        print(
            f"{panel_title}: delta range [{delta.min():.6g}, {delta.max():.6g}], "
            f"mean |delta| = {mean_abs:.6g}, "
            f"max |delta| = {max_abs:.6g}{percentage_note}"
        )

    fig.suptitle(title)

    if save_path is not None:
        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(save_path, dpi=150)
    if show:
        plt.show()
    return fig, axes


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("digitized_amorph", type=Path)
    parser.add_argument("digitized_cryst", type=Path)
    parser.add_argument("real_amorph", type=Path)
    parser.add_argument("real_cryst", type=Path)
    parser.add_argument("--save", type=Path, default=None)
    parser.add_argument(
        "--no-show", action="store_true", help="Do not open the plot window."
    )
    args = parser.parse_args(argv)

    compare_samples(
        args.digitized_amorph,
        args.digitized_cryst,
        args.real_amorph,
        args.real_cryst,
        show=not args.no_show,
        save_path=args.save,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
