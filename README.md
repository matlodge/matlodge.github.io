# Matlodge

[![DOI](https://zenodo.org/badge/github/794177890.svg)](https://doi.org/10.5281/zenodo.25638658)

Matlodge is a database and static web explorer for the optical properties of phase-change materials. Select a material and one or more samples to compare refractive index `n` and extinction coefficient `k` for amorphous and crystalline phases, plus their contrast values `Δn` and `Δk`.

The site has no application backend. The data is compiled into a SQLite database and loaded in the browser with SQLite-WASM (`sql.js`).

## Documentation

- [doc/app_internals_description.md](doc/app_internals_description.md) — code walkthrough and architecture for developers.
- [AGENTS.md](AGENTS.md) — commands, invariants, current data state and verification steps for contributors and coding agents.

## Quick start

```bash
npm install
npm run db:build
npm run dev
```

`npm run dev` and `npm run build` also run `db:build` automatically.

Open the Vite URL shown in the terminal, then:

1. choose a material;
2. choose a sample;
3. click **Add sample**.

The default comparison is `Δ = crystalline − amorphous`.

## Sharing a comparison

Use the **Share** button in the **Optical properties** header to open a dialog with a link to the current comparison. The selected samples are encoded in the query string as `s01`, `s02`, … in display order:

```text
https://matlodge.github.io/?s01=Sb2S3_2&s02=Ge2Sb2Te5_1
```

Opening the link restores that selection. The material and sample dropdowns are also set to `s01`, so the source line under the selector matches the first shared sample; because that sample is already selected, **Add sample** is disabled. Sample ids that are no longer present in the database are skipped and listed in a notice. The browser URL is also kept in sync with the current selection through `history.replaceState`, so reloading or bookmarking the page preserves it without adding history entries.

## Downloading data

The **Download data** button in the **Sample details** header opens a dialog listing the selected samples and their exported files. **Download Samples** creates a ZIP named `madloge-samples-YYYY-MM-DD_HH-MM-SS.zip` with a top folder of the same name containing:

- `README.md` — provenance for each sample and a Matlodge URL that reopens the selection;
- `<sample_id>_amorph.txt` and `<sample_id>_cryst.txt` — tab-separated `lambda` (nm), `n`, `k` data for the amorphous and crystalline datasets.

## Production build

```bash
npm run build
npm run preview
```

The deployable static site is written to `dist/`. It contains:

- the React application;
- `dist/data/matlodge.sqlite`;
- the SQLite-WASM binary.

## Data pipeline

`scripts/build_database.py` reads:

- `data/pcms.csv` for sample, source and preparation metadata;
- `data/*.txt` for TSV optical data (`lambda`, `n`, `k`; lambda in nm).

It writes:

- `public/data/matlodge.sqlite` — the runtime database;
- `build/db-report.json` — import counts, skipped rows, warnings and parsed-file statistics.

Every metadata row is imported. The reported PCM thickness is stored verbatim as text in `sample.pcm_thickness` (e.g. `100 nm`, `100 nm and 1 µm`, `600-750 nm`), and capping-layer thicknesses are stored verbatim as text in `capping_layer.thickness`, so neither the sample nor its optical data is lost. The expected number of valid samples and datasets is defined by `N_SAMPLES` in [scripts/test_build_database.py](scripts/test_build_database.py). Missing optional values are stored as `NULL`.

Run the database checks with:

```bash
npm run test
```

## Database schema

The schema follows `doc/domain.puml`:

- `material`, `source`, `sample`
- `capping_layer`
- `refractive_index_dataset` (phase, source file) — at most one dataset per sample and phase; extraction method, measurement method, fitting model and fitting-parameter availability live on `sample`
- `optical_data_point` (`dataset_id`, `lambda_nm`, `n`, `k`)
- reference tables `phase`, `extraction_method`, `measurement_method`, `fitting_model` and `deposition_method`
- `build_info` for build metadata

The browser opens the SQLite file read-only and computes Δ curves locally from the selected amorphous and crystalline datasets. No SQL endpoint or server-side database exists.

## Deployment

The repository is the GitHub Pages organization site `matlodge/matlodge.github.io`, published at `https://matlodge.github.io/`.

A workflow is included at `.github/workflows/deploy.yml`. Enable GitHub Pages and set the source to **GitHub Actions** in the repository settings. The workflow builds the database, runs the tests/build, and publishes `dist/`.

The Vite config uses relative asset paths, so the same build works at the organization site root and under a project subpath.

## Project layout

```text
data/                     raw metadata and TSV files
scripts/build_database.py metadata + TSV -> SQLite
scripts/test_build_database.py
public/                   static assets copied into the build
src/                      React application
  lib/sqlite.ts           SQLite-WASM initialization and queries
  lib/delta.ts            Δn / Δk interpolation
  lib/share.ts            share-link parsing and URL building
  lib/sampleExport.ts     selected-sample ZIP and README export
  lib/zip.ts              minimal store-method ZIP writer
  components/             selector, dialogs, plot grid and details
doc/domain.puml            domain model
```

## The name `Matlodge`

Without many spoilers, the name of this project comes from the Twin Peaks TV series, where there is a "duality of lodges", just as there is a duality of phases in a phase-change material.
