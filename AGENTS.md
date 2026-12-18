# AGENTS.md

Quick-start context for a new coding session on Matlodge.

## Project summary

Matlodge is a static single-page web explorer for the optical properties of phase-change materials. Users choose a material and one or more samples, then compare refractive index `n`, extinction coefficient `k`, and their contrast values `Δn` and `Δk` for amorphous and crystalline phases.

There is no application backend and no HTTP API. The site ships a read-only SQLite database as a static asset and queries it in the browser with `sql.js` (SQLite-WASM).

User-facing documentation is [README.md](README.md); the narrative code walkthrough is [doc/app_internals_description.md](doc/app_internals_description.md). This file is the operational reference for coding agents: commands, invariants, current data state, gotchas and verification. Treat the code, tests and these documents as the source of truth.

## Quick start

```bash
npm install
npm run dev
```

`npm run dev` and `npm run build` run `db:build` automatically via npm `predev` and `prebuild` hooks.

Useful commands:

```bash
npm run db:build      # data/ -> public/data/matlodge.sqlite
npm run dev           # Vite development server
npm run test          # Python parser, import and docs tests
npm run build         # TypeScript check + Vite production build
npm run preview       # Preview dist/
```

The production site is written to `dist/`. Vite 7 requires Node 20.19+ or 22.12+. The data builder uses Python 3.12+ and only the standard library.

## Current expected state

- The expected number of valid samples is defined by `N_SAMPLES` in [scripts/test_build_database.py](scripts/test_build_database.py); the test expects two datasets per sample. Build-time optical point counts, file size and import totals are recorded in `build/db-report.json`.
- Every metadata row is imported: ambiguous thicknesses (e.g. `100 nm and 1 µm`, `600-750 nm`) keep the original text in `samples.pcm_thickness_text` instead of being rejected.
- Metadata-only samples are not inserted because the domain model requires each sample to have datasets.
- Sample ids have the form `<material>_<sample_code>`, where each sample code is a number plus an optional letter (e.g. `Sb2S3_12a`, `Sb2S3_12b`). Samples with different ids are distinct even when their base numbers match; both phases are stored per id.
- The generated database is `public/data/matlodge.sqlite`. It is gitignored and must be regenerated, not hand-edited.
- The build report is `build/db-report.json`; it is also gitignored and is not served to the browser.
- The database build currently succeeds and `npm run test` has 100% passing tests.

## Architecture

```text
data/pcms.csv + data/*.txt
        │
        ▼
scripts/build_database.py
        │
        ▼
public/data/matlodge.sqlite
        │
        ▼
React + TypeScript + Vite
        │
        └── sql.js reads the database in the browser
        │
        ▼
GitHub Pages
```

Key architectural rules:

- Keep the application static. Do not introduce a server, API, serverless functions, or a runtime database dependency without an explicit product decision.
- Keep the database same-origin. The browser fetches `data/matlodge.sqlite`; do not move it to a third-party origin.
- The browser opens the database read-only and loads the complete file into memory. At the current size this is intentional.
- Delta curves are derived in the browser from the amorphous and crystalline datasets; they are not stored in SQLite.
- The database is rebuilt from scratch on every `db:build`; there are no migrations.

## Repository map

| Path | Responsibility |
| --- | --- |
| [index.html](index.html) | HTML shell and `#root` element |
| [src/main.tsx](src/main.tsx) | Mounts React and imports global CSS |
| [src/App.tsx](src/App.tsx) | Owns application state, data loading, add/remove logic and page composition |
| [src/components/SampleSelector.tsx](src/components/SampleSelector.tsx) | Material/sample dropdowns and Add button |
| [src/components/SelectedSamples.tsx](src/components/SelectedSamples.tsx) | Selected-sample chips, colours and clear/remove actions |
| [src/components/ShareDialog.tsx](src/components/ShareDialog.tsx) | Share-link dialog, URL field and clipboard copy |
| [src/components/AboutDialog.tsx](src/components/AboutDialog.tsx) | About dialog with project, provenance, license, citation and contribution information |
| [src/components/DownloadDialog.tsx](src/components/DownloadDialog.tsx) | Sample-data download dialog and ZIP action |
| [src/components/OpticalPlotGrid.tsx](src/components/OpticalPlotGrid.tsx) | Builds Plotly traces and shared x-axis state |
| [src/components/PlotPanel.tsx](src/components/PlotPanel.tsx) | React wrapper around one Plotly chart |
| [src/components/SampleDetails.tsx](src/components/SampleDetails.tsx) | Source and sample-preparation metadata cards |
| [src/lib/sqlite.ts](src/lib/sqlite.ts) | SQLite-WASM initialization, queries and row-to-TypeScript mapping |
| [src/lib/delta.ts](src/lib/delta.ts) | Δn/Δk interpolation and calculation |
| [src/lib/units.ts](src/lib/units.ts) | X-axis nm ↔ eV conversion, axis titles and hover labels |
| [src/lib/formula.ts](src/lib/formula.ts) | Chemical-formula display formatting with Unicode subscript digits |
| [src/lib/colors.ts](src/lib/colors.ts) | MATLAB `increasing_color3` palette for the selected lines |
| [src/lib/citation.ts](src/lib/citation.ts) | Source citation formatting from first author and year |
| [src/lib/share.ts](src/lib/share.ts) | `s01`, `s02`, … query-parameter parsing and share-URL building |
| [src/lib/sampleExport.ts](src/lib/sampleExport.ts) | Selected-sample ZIP, TSV datasets and README provenance export |
| [src/lib/zip.ts](src/lib/zip.ts) | Minimal store-method ZIP writer and CRC32 |
| [src/types.ts](src/types.ts) | Shared TypeScript types |
| [src/plotly.d.ts](src/plotly.d.ts) | Type declarations for the untyped Plotly distribution |
| [src/vite-env.d.ts](src/vite-env.d.ts) | Vite client and `import.meta.env` type declarations |
| [src/styles.css](src/styles.css) | Global styling and responsive plot grid |
| [scripts/build_database.py](scripts/build_database.py) | CSV/TSV -> SQLite import pipeline |
| [scripts/test_build_database.py](scripts/test_build_database.py) | Parser and current-data build tests |
| [scripts/test_docs.py](scripts/test_docs.py) | Checks that every TypeScript source file appears in the repository map |
| [data/](data/) | Raw metadata and TSV optical files |
| [doc/domain.puml](doc/domain.puml) | Domain model |
| [.github/workflows/deploy.yml](.github/workflows/deploy.yml) | GitHub Pages build/deploy workflow |
| [public/miciu-aei.jpg](public/miciu-aei.jpg) | Funding logos (MICIU + AEI) shown in the site footer |

## Frontend behavior

- The app is one screen and there is no router. The only URL state is the optional `s01`, `s02`, … sample-selection parameters used by share links; they are read at startup and kept in sync with the current selection through `history.replaceState`.
- Material and sample selection use native `<select>` controls, not searchable comboboxes.
- Each sample option is labelled with its id, the source citation and the
  wavelength window shared by its amorphous and crystalline data
  (e.g. `Sb2S3_2 · Gutiérrez et al. (2022) · 200–1650 nm`), the last being the
  domain used by the Δ plots. Samples without an overlap fall back to the single
  phase's range; disjoint ranges show the id and citation only.
- A sample can be added only once; the selected-sample limit is 8.
- Material formulations are shown with Unicode subscript digits (`Ge₂Sb₂Te₅`)
  via `formatFormula`; native `<select>` options cannot hold `<sub>` markup, so
  stored ASCII values are converted only at display time.
- Samples can come from the same or different materials.
- Colours come from [src/lib/colors.ts](src/lib/colors.ts), a port of the MATLAB `increasing_color3(n)` helper: the palette is computed from the current number of selected samples, so every line is recoloured when a sample is added or removed. One colour per sample is reused across all four plots.
- Crystalline lines are solid; amorphous lines are dashed. The line-style key is
  shown in the n and k plot cards; the Δ cards carry only their title.
- Δ plots are one line per sample and use `Δ = crystalline − amorphous`, with a zero line.
- The x-axis is λ in nm by default and can be switched to photon energy E (eV)
  using the `nm` / `eV` control; either unit can be toggled between linear and
  logarithmic.
- X-axis zoom is shared across the four charts; each chart is a separate Plotly instance.
- The **Share** button in the plot header (right of the log-axis toggle) opens [src/components/ShareDialog.tsx](src/components/ShareDialog.tsx) with the current selection encoded as `s01`, `s02`, … in the query string. The dialog provides a read-only URL field and a clipboard-copy button. Opening a share link restores the selection; the material and sample dropdowns are set to `s01` (so **Add sample** is disabled because it is already selected), and ids that no longer exist are skipped with a notice. The address bar is kept in sync with the selection via `history.replaceState`, so reloading or bookmarking preserves it without adding back/forward history entries.
- The **Download data** button in the Sample details header opens [src/components/DownloadDialog.tsx](src/components/DownloadDialog.tsx). It lists the selected samples and their exported files; **Download Samples** builds a `madloge-samples-YYYY-MM-DD_HH-MM-SS.zip` with a same-named top folder containing `README.md` and `<sample_id>_amorph.txt` / `<sample_id>_cryst.txt` TSV files (`lambda`, `n`, `k`). The README carries per-sample provenance and a Matlodge share URL; phases missing from the database are omitted.
- The sample details cards show source DOI/title, extraction method, measurement method, fitting model, parameter availability, deposition method, thickness and capping layer.
- The source line under the selector shows the publication title followed by the
  first author and year (`Title · Fang et al. (2021)`); the details cards repeat
  the same citation after their title. Both come from the `first_author` and
  `publication_year` CSV columns, stored per DOI in the `sources` table.
- The footer carries the funding acknowledgment: "Proyecto PID2025-169188NA-I00
  financiado por" followed by `public/miciu-aei.jpg` (a downscaled derivative of
  the original MICIU/AEI logo; do not ship the full-resolution source).
- Additional crystalline or reamorphized datasets are stored and noted in the details card, but the plots use the canonical pair: base amorphous and base crystalline, falling back to `_cryst_1` when no base crystalline file exists.

## Data pipeline

The builder reads [data/pcms.csv](data/pcms.csv) and all `data/*.txt` files. The `.txt` files are tab-separated optical data with `lambda`, `n`, `k`; lambda is in nm.

Important current input quirks:

- `.txt` files do not have a header line. Validation throws an error if they do.
- Some files have a trailing fourth empty column.
- Filenames include the `_m_amorph.txt`, `_m_cryst.txt` suffix, depending on whether they represent the amorphous or the crystaline phase data.
- The parser ignores trailing empty columns, drops invalid rows, sorts by lambda, and deduplicates wavelengths.

Thickness policy:

- A single numeric thickness in nm is stored numerically in `samples.pcm_thickness_nm`.
- Missing thickness becomes `NULL`.
- Anything else (two values, a range, µm, non-nm units) is kept verbatim in `samples.pcm_thickness_text` and the row is still imported together with its optical datasets. Current examples: `Sb2S3_2` → `100 nm and 1 µm`; Ge–Sn–Sb–Te–Se samples → `600-750 nm`.
- The report lists these rows in `thicknessTextRows` and in `warnings`, so nothing is dropped silently.
- `source_model_has_parameters` accepts `available` and the existing typo `avialable` as true.
- `capping_layer = none` produces no capping-layer row.
- A capping layer whose thickness is not a numeric nm value keeps the sample, stores the material, and keeps the original text in `capping_layers.thickness_text` (e.g. `100-atomic-layer Al2O3 film`).
- Missing optional values are stored as `NULL`, not as text markers.

The schema is defined in [scripts/build_database.py](scripts/build_database.py) and follows [doc/domain.puml](doc/domain.puml). Main tables: `materials`, `sources`, `samples`, `capping_layers`, `refractive_index_datasets`, `optical_data_points`, reference vocabulary tables and `build_info`.

## Where to make common changes

- **Add/modify a plot**: [src/components/OpticalPlotGrid.tsx](src/components/OpticalPlotGrid.tsx) for traces and chart assignment; [src/components/PlotPanel.tsx](src/components/PlotPanel.tsx) for Plotly layout and interaction.
- **Change selection behavior**: [src/App.tsx](src/App.tsx), then [src/components/SampleSelector.tsx](src/components/SampleSelector.tsx) or [src/components/SelectedSamples.tsx](src/components/SelectedSamples.tsx).
- **Change share links**: [src/lib/share.ts](src/lib/share.ts) for parameter encoding and parsing, the startup restore logic in [src/App.tsx](src/App.tsx), and [src/components/ShareDialog.tsx](src/components/ShareDialog.tsx) for the dialog.
- **Change the data export**: [src/lib/sampleExport.ts](src/lib/sampleExport.ts) for filenames, TSV contents and README provenance; [src/lib/zip.ts](src/lib/zip.ts) for the archive writer; [src/components/DownloadDialog.tsx](src/components/DownloadDialog.tsx) for the dialog.
- **Change database queries or add query helpers**: [src/lib/sqlite.ts](src/lib/sqlite.ts); update shared types in [src/types.ts](src/types.ts).
- **Change delta sign or interpolation**: [src/lib/delta.ts](src/lib/delta.ts); keep axis labels and tooltip text consistent.
- **Change metadata cards**: [src/components/SampleDetails.tsx](src/components/SampleDetails.tsx).
- **Change visual layout**: [src/styles.css](src/styles.css).
- **Change import rules, schema or the expected sample count**: [scripts/build_database.py](scripts/build_database.py), then update the tests, including `N_SAMPLES` in [scripts/test_build_database.py](scripts/test_build_database.py). Update [README.md](README.md) and [doc/app_internals_description.md](doc/app_internals_description.md) only when user-facing behavior or the architecture changes.
- **Change deployment**: [vite.config.ts](vite.config.ts) and [.github/workflows/deploy.yml](.github/workflows/deploy.yml).

## Verification

Run before finishing a change:

```bash
npm run test
npm run build
```

`npm run test` also runs [scripts/test_docs.py](scripts/test_docs.py), which checks that every `src/**/*.ts(x)` file appears in the repository map above.

The UI has been smoke-tested with headless Chromium at desktop and mobile sizes, including adding/removing samples and checking for horizontal overflow. There is currently no committed React unit, component or Playwright E2E test suite; do not assume those commands exist. If you add one, add the corresponding dependency, configuration, npm script and CI step.

External metadata validation, if available:

```bash
frictionless validate data/datapackage.json
```

## Gotchas

- Do not assume older design notes match the current code. Verify behavior against the source, tests and current documentation.
- `src/components/PlotPanel.tsx` intentionally uses a direct Plotly DOM API because Plotly is not a React library. Preserve its resize, relayout and cleanup behavior.
- The Plotly bundle is large and is split into a separate Vite chunk. Do not import another full Plotly build unless necessary.
- `vite.config.ts` uses `base: "./"` and DB/WASM paths rely on relative resolution. Keep relative paths when changing deployment.
- `public/data/matlodge.sqlite` is ignored by Git. A missing database is fixed with `npm run db:build`, not by editing JSON or checking in a binary by accident.
- The app intentionally uses native selectors because the sample count is small. If you add search, preserve keyboard accessibility and the existing controlled-component data flow.
- No React state library, router, Tailwind or CSS Modules are used. Styling is one global stylesheet.
- The application is deployed through GitHub Actions to GitHub Pages. The repository is the organization site `matlodge/matlodge.github.io`, served at `https://matlodge.github.io/`; Pages must use **GitHub Actions** as its source.
