#!/usr/bin/env python3
"""Build a consistently gridded, smoothed optical-constants dataset.

Rules
-----
* NaN cells are treated as missing.  All NaNs in this dataset sit at the
  beginning/end of a spectrum, so each file is trimmed to its longest
  contiguous run of rows where both n and k are finite.
  EXCEPTION: for the ids in FILL_K_ZERO_IDS (currently GeSe_1) a trailing
  block of NaN in k means "k = 0" (no absorption).  n continues across
  that block, so filling k with 0 keeps the full spectral range.
* Isolated gross outliers (e.g. the single-point k = 457 spike in
  Ge2Sb2Te3S2_1_m_cryst) are removed with a Hampel-style filter before
  interpolation, otherwise smoothing would smear them into artificial peaks.
* For every sample id (XX_yy) all processed spectra share the same
  wavelength range  [max(lambda_min), min(lambda_max)]  and one log-spaced
  wavelength grid with N = number of native points of the sparsest phase
  inside that range.
* n and k are interpolated with PCHIP on log(lambda) and smoothed with a
  Savitzky-Golay filter (polyorder 2, window = 1 % of the log span in
  points).  If the grid is too coarse for a 1 % window (N < 450) the curve
  is left unsmoothed instead of applying an over-wide filter.
* Originals live in original/ and are never modified.
"""

import csv
import glob
import math
import os
import re
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import median_filter
from scipy.signal import savgol_filter

# Replace as required with the original and source directories
ORIG_DIR = "original"
OUT_DIR = "processed"

FILL_K_ZERO_IDS = {"GeSe_1"}   # trailing k=NaN means k=0 for these ids only
SMOOTH_FRACTION = 0.01         # window = 1 % of the log-lambda span
MIN_SMOOTH_POINTS = 5          # below this the grid is too coarse to smooth
ROUND_STEP = 10                # sample bounds are rounded inward to multiples of this (nm)
MIN_POINTS = 10
DESPIKE_WINDOW = 7
DESPIKE_NSIG = 8.0
DESPIKE_FLOOR = 0.05           # outlier must exceed 5 % of the file's max |y|
NAME_RE = re.compile(r"^(.*_\d+)_m_(.+)\.txt$")


def load_spectrum(path):
    lam, n, k = [], [], []
    with open(path, errors="replace") as fh:
        for line in fh:
            parts = line.split()
            if len(parts) < 3:
                continue
            try:
                a, b, c = (float(x) for x in parts[:3])
            except ValueError:
                continue
            lam.append(a)
            n.append(b)
            k.append(c)
    return np.array(lam), np.array(n), np.array(k)


def fill_trailing_k_zeros(n, k):
    """Fill a trailing NaN block of k with 0 where n is finite.

    Only a trailing block is filled: a leading k = NaN sits in the UV where
    absorption is large, so it must not be interpreted as zero.
    """
    k = k.copy()
    filled = 0
    i = len(k) - 1
    while i >= 0 and np.isnan(k[i]) and np.isfinite(n[i]):
        k[i] = 0.0
        filled += 1
        i -= 1
    return k, filled


def trim_edges(lam, n, k):
    """Keep the longest leading-to-trailing run where n and k are finite.

    Returns the trimmed arrays plus the slice that was kept so that parallel
    arrays (e.g. the original, unwrapped k) can be trimmed identically.
    """
    ok = np.isfinite(n) & np.isfinite(k) & np.isfinite(lam)
    if not ok.any():
        raise ValueError("no finite values")
    idx = np.flatnonzero(ok)
    lo, hi = idx[0], idx[-1]
    if not (np.isfinite(n[lo:hi + 1]).all() and
            np.isfinite(k[lo:hi + 1]).all()):
        raise ValueError("interior missing values (not edge-only)")
    if np.any(np.diff(lam[lo:hi + 1]) <= 0):
        raise ValueError("wavelength is not strictly increasing")
    return lam[lo:hi + 1], n[lo:hi + 1], k[lo:hi + 1], slice(lo, hi + 1)


def despike(y, window=DESPIKE_WINDOW, nsig=DESPIKE_NSIG, floor=DESPIKE_FLOOR):
    """Replace isolated gross outliers by the local median."""
    if len(y) < window + 2:
        return y.copy(), 0
    med = median_filter(y, size=window, mode="nearest")
    dev = np.abs(y - med)
    mad = median_filter(dev, size=window, mode="nearest") * 1.4826
    thr = np.maximum.reduce([
        np.full_like(y, nsig) * mad,
        np.full_like(y, floor * float(np.max(np.abs(y)))),
        np.full_like(y, 1e-9),
    ])
    bad = dev > thr
    if not bad.any():
        return y.copy(), 0
    out = y.copy()
    out[bad] = med[bad]
    return out, int(bad.sum())


def odd_window(n_points):
    w = int(round(SMOOTH_FRACTION * n_points))
    if w % 2 == 0:
        w += 1
    if w > n_points:
        w = n_points if n_points % 2 == 1 else n_points - 1
    return w


def smooth(y, window):
    if window < MIN_SMOOTH_POINTS:
        return y.copy(), False
    return savgol_filter(y, window_length=window, polyorder=2,
                         mode="interp"), True


def rel_rms(diff, ref, mask=None):
    if mask is not None:
        diff, ref = diff[mask], ref[mask]
    if len(ref) == 0:
        return float("nan")
    denom = math.sqrt(float(np.mean(ref ** 2)))
    return float("nan") if denom == 0 else math.sqrt(float(np.mean(diff ** 2))) / denom


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    files = sorted(glob.glob(os.path.join(ORIG_DIR, "*.txt")))
    by_id = {}
    for path in files:
        m = NAME_RE.match(os.path.basename(path))
        if not m:
            sys.exit("unparsed filename: " + path)
        by_id.setdefault(m.group(1), []).append((m.group(2), path))

    range_rows, comp_rows, grid_errors, long_rows = [], [], [], []

    for sid in sorted(by_id):
        entries = []
        for phase, path in by_id[sid]:
            lam0, n0, k0 = load_spectrum(path)
            k_work, filled = (fill_trailing_k_zeros(n0, k0)
                              if sid in FILL_K_ZERO_IDS else (k0.copy(), 0))
            fill_lam = None
            if filled:
                fmask = np.isnan(k0) & np.isfinite(n0)
                fill_lam = float(lam0[fmask][0])
            lam, n, k, sl = trim_edges(lam0, n0, k_work)
            k_orig = k0[sl]                      # may still contain NaN
            n_d, n_bad = despike(n)
            k_d, k_bad = despike(k)
            entries.append({"phase": phase, "path": path, "lam": lam,
                            "n": n, "k": k, "k_orig": k_orig,
                            "n_d": n_d, "k_d": k_d,
                            "despiked": n_bad + k_bad, "filled": filled,
                            "fill_lam": fill_lam})

        lo = max(float(e["lam"][0]) for e in entries)
        hi = min(float(e["lam"][-1]) for e in entries)
        if hi <= lo:
            sys.exit(f"{sid}: empty intersection")
        lo_unrounded, hi_unrounded = lo, hi
        if ROUND_STEP:
            # round the bounds inward so the sample range is always a whole
            # multiple of ROUND_STEP nm without extending beyond the data
            lo = math.ceil(lo / ROUND_STEP) * ROUND_STEP
            hi = math.floor(hi / ROUND_STEP) * ROUND_STEP
            if hi <= lo:
                sys.exit(f"{sid}: empty range after rounding to {ROUND_STEP} nm")
        rounded = (lo != lo_unrounded) or (hi != hi_unrounded)
        inside = [int(np.count_nonzero((e["lam"] >= lo - 1e-9) &
                                       (e["lam"] <= hi + 1e-9)))
                  for e in entries]
        n_points = max(MIN_POINTS + 1, min(inside))
        grid = np.exp(np.linspace(math.log(lo), math.log(hi), n_points))
        ln_grid = np.log(grid)
        window = odd_window(n_points)

        span_before = max(float(e["lam"][-1] - e["lam"][0]) for e in entries)
        span_after = hi - lo
        pct_removed = 100.0 * (span_before - span_after) / span_before
        despiked_total = sum(e["despiked"] for e in entries)
        filled_total = sum(e["filled"] for e in entries)

        phases_out = []
        for e in entries:
            lam = e["lam"]
            idx = np.flatnonzero((lam >= lo - 1e-9) & (lam <= hi + 1e-9))
            # keep one measured point on each side so the interpolation at the
            # rounded bounds is an interpolation, not an extrapolation
            if idx[0] > 0:
                idx = np.r_[idx[0] - 1, idx]
            if idx[-1] < len(lam) - 1:
                idx = np.r_[idx, idx[-1] + 1]
            x = np.log(lam[idx])
            xu, ui = np.unique(x, return_index=True)
            n_raw = PchipInterpolator(xu, e["n"][idx][ui])(ln_grid)
            n_dsp = PchipInterpolator(xu, e["n_d"][idx][ui])(ln_grid)
            k_dsp = PchipInterpolator(xu, e["k_d"][idx][ui])(ln_grid)

            n_s, did_n = smooth(n_dsp, window)
            if e["fill_lam"] is not None:
                # Smooth only the measured part, then extend k = 0.  Smoothing
                # across the step would produce a spurious bump at the cut-off.
                cut = int(np.searchsorted(grid, e["fill_lam"] - 1e-9))
                k_s = np.zeros_like(grid)
                k_s[:cut] = smooth(k_dsp[:cut], window)[0]
            else:
                k_s = smooth(k_dsp, window)[0]
            k_s = np.maximum(k_s, 0.0)          # SG may undershoot near k=0

            # ---- comparison vs the ORIGINAL k (NaN-aware) ------------------
            k_orig = e["k_orig"]
            k_fin = np.isfinite(k_orig)
            if k_fin.sum() >= 2:
                klo, khi = float(lam[k_fin][0]), float(lam[k_fin][-1])
                sel = (grid >= klo - 1e-9) & (grid <= khi + 1e-9)
                k_ref = PchipInterpolator(np.log(lam[k_fin]),
                                          k_orig[k_fin])(ln_grid)
            else:
                sel = np.zeros(len(grid), dtype=bool)
                k_ref = np.full(len(grid), np.nan)

            n_maxabs = float(np.max(np.abs(n_s - n_raw)))
            n_rrms = rel_rms(n_s - n_raw, n_raw)
            if sel.any():
                k_maxabs = float(np.max(np.abs(k_s[sel] - k_ref[sel])))
                kmask = np.abs(k_ref[sel]) > 1e-3
                k_rrms = rel_rms(k_s[sel] - k_ref[sel], k_ref[sel], kmask)
                s_k_rrms = rel_rms(k_s[sel] - k_dsp[sel], k_dsp[sel], kmask)
            else:
                k_maxabs = k_rrms = s_k_rrms = float("nan")
            s_n_rrms = rel_rms(n_s - n_dsp, n_dsp)

            flags = []
            if n_maxabs > 0.03 or n_rrms > 0.01:
                flags.append("n_change>threshold")
            if (k_maxabs == k_maxabs and
                    (k_maxabs > 0.05 or k_rrms > 0.05)):
                flags.append("k_change>threshold")
            if e["despiked"]:
                flags.append(f"despiked={e['despiked']}")
            if e["filled"]:
                flags.append(f"k_NaN->0 filled={e['filled']}")

            def fmt(v):
                return "" if v != v else round(v, 6)

            comp_rows.append({
                "file": os.path.basename(e["path"]), "sample_id": sid,
                "phase": e["phase"],
                "n_maxabs": fmt(n_maxabs), "n_relRMS": fmt(n_rrms),
                "k_maxabs": fmt(k_maxabs), "k_relRMS": fmt(k_rrms),
                "smoothing_n_relRMS": fmt(s_n_rrms),
                "smoothing_k_relRMS": fmt(s_k_rrms),
                "despiked_points": e["despiked"],
                "k_filled_points": e["filled"],
                "flag": "; ".join(flags),
            })

            out_path = os.path.join(OUT_DIR, os.path.basename(e["path"]))
            with open(out_path, "w") as fh:
                for xv, nv, kv in zip(grid, n_s, k_s):
                    fh.write(f"{xv:.6f}\t{nv:.6f}\t{kv:.6f}\n")
            phases_out.append((e["phase"], grid))
            long_rows.append((sid, e["phase"], grid, n_s, k_s))

        ref = phases_out[0][1]
        for phase, g in phases_out[1:]:
            if len(g) != len(ref) or not np.allclose(g, ref, rtol=0, atol=1e-9):
                grid_errors.append(f"{sid}:{phase}")

        if window < MIN_SMOOTH_POINTS:
            sm = f"not smoothed (grid too coarse, N={n_points})"
        else:
            sm = f"{window} points"
        flags = []
        if rounded:
            flags.append(f"bounds rounded inward to {ROUND_STEP} nm")
        if pct_removed > 0.01:
            flags.append(f"span_loss={pct_removed:.1f}%")
        if filled_total:
            flags.append(f"k_NaN->0 filled={filled_total}")
        range_rows.append({
            "sample_id": sid, "n_files": len(entries),
            "lambda_min_nm": f"{lo:.4f}", "lambda_max_nm": f"{hi:.4f}",
            "n_points": n_points,
            "smoothing_window_points": sm,
            "phase_ranges_before": " | ".join(
                f"{e['phase']}:{e['lam'][0]:.2f}-{e['lam'][-1]:.2f}"
                for e in entries),
            "pct_span_removed": f"{pct_removed:.2f}",
            "despiked_points": despiked_total,
            "k_filled_points": filled_total,
            "flags": "; ".join(flags),
        })

    with open(os.path.join(OUT_DIR, "range_report.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(range_rows[0]))
        w.writeheader()
        w.writerows(range_rows)
    with open(os.path.join(OUT_DIR, "comparison_report.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(comp_rows[0]))
        w.writeheader()
        w.writerows(comp_rows)
    with open(os.path.join(OUT_DIR, "spectra_long.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["sample_id", "phase", "lambda_nm", "n", "k"])
        for sid, phase, g, n_s, k_s in long_rows:
            for xv, nv, kv in zip(g, n_s, k_s):
                w.writerow([sid, phase, f"{xv:.6f}", f"{nv:.6f}", f"{kv:.6f}"])

    print(f"processed ids   : {len(by_id)}")
    print(f"processed files : {len(comp_rows)}")
    print(f"grid mismatches : {len(grid_errors)} {grid_errors}")
    print(f"despiked points : "
          f"{sum(int(r['despiked_points']) for r in range_rows)}")
    print(f"k NaN->0 points : "
          f"{sum(int(r['k_filled_points']) for r in range_rows)}")
    print(f"unsmoothed ids  : "
          f"{sum(1 for r in range_rows if str(r['smoothing_window_points']).startswith('not'))}")
    print("\nlargest total n changes (vs original):")
    for r in sorted(comp_rows, key=lambda r: -float(r["n_relRMS"] or 0))[:5]:
        print(f"  {r['file']:34s} n_maxabs={r['n_maxabs']} n_relRMS={float(r['n_relRMS'])*100:6.3f}%  {r['flag']}")
    print("\nlargest total k changes (vs original):")
    for r in sorted(comp_rows, key=lambda r: -float(r["k_relRMS"] or 0))[:5]:
        print(f"  {r['file']:34s} k_maxabs={r['k_maxabs']} k_relRMS={float(r['k_relRMS'])*100:7.3f}%  {r['flag']}")
    flagged = [r for r in comp_rows if r["flag"]]
    print(f"\nflagged files   : {len(flagged)}")
    for r in flagged:
        print(f"  {r['file']:34s} {r['flag']}")
    print("\nlargest span reductions:")
    for r in sorted((r for r in range_rows if float(r["pct_span_removed"]) > 0.01),
                    key=lambda r: -float(r["pct_span_removed"]))[:8]:
        print(f"  {r['sample_id']:22s} {r['lambda_min_nm']:>9s}-"
              f"{r['lambda_max_nm']:<9s} nm  -{r['pct_span_removed']}%")


if __name__ == "__main__":
    main()
