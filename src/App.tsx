import { useCallback, useEffect, useMemo, useState } from "react";
import { OpticalPlotGrid } from "./components/OpticalPlotGrid";
import { SampleDetails } from "./components/SampleDetails";
import { SampleSelector } from "./components/SampleSelector";
import { SelectedSamples } from "./components/SelectedSamples";
import { ShareDialog } from "./components/ShareDialog";
import {
  fetchMaterials,
  fetchSampleBundle,
  fetchSampleCount,
  fetchSamples,
  fetchSampleSummaries,
} from "./lib/sqlite";
import { withPalette } from "./lib/colors";
import { formatFormula } from "./lib/formula";
import { buildShareUrl, parseSharedSampleIds } from "./lib/share";
import { type XUnit } from "./lib/units";
import type {
  MaterialSummary,
  SampleBundle,
  SampleSummary,
  SelectedSample,
} from "./types";

const MAX_SAMPLES = 8;
const LOGO_URL = `${import.meta.env.BASE_URL}favicon.svg`;

type AppStatus = "loading" | "ready" | "error";

async function loadSharedSelection(ids: string[]): Promise<{
  samples: SelectedSample[];
  missingIds: string[];
}> {
  if (ids.length === 0) return { samples: [], missingIds: [] };

  const summaries = await fetchSampleSummaries(ids);
  const loaded = await Promise.all(
    summaries.map(async (summary) => {
      try {
        const bundle = await fetchSampleBundle(summary.id);
        return { summary, bundle };
      } catch {
        return null;
      }
    }),
  );
  const items = loaded.filter(
    (item): item is { summary: SampleSummary; bundle: SampleBundle } =>
      item !== null,
  );
  const loadedIds = new Set(items.map((item) => item.summary.id));
  return {
    samples: withPalette(items),
    missingIds: ids.filter((id) => !loadedIds.has(id)),
  };
}

export default function App() {
  const [status, setStatus] = useState<AppStatus>("loading");
  const [fatalError, setFatalError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [materials, setMaterials] = useState<MaterialSummary[]>([]);
  const [totalSamples, setTotalSamples] = useState(0);
  const [materialId, setMaterialId] = useState<number | null>(null);
  const [samples, setSamples] = useState<SampleSummary[]>([]);
  const [samplesLoading, setSamplesLoading] = useState(false);
  const [sampleId, setSampleId] = useState("");

  const [selected, setSelected] = useState<SelectedSample[]>([]);
  const [adding, setAdding] = useState(false);
  const [logX, setLogX] = useState(false);
  const [xUnit, setXUnit] = useState<XUnit>("nm");
  const [shareOpen, setShareOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [materialList, sampleCount] = await Promise.all([
          fetchMaterials(),
          fetchSampleCount(),
        ]);
        if (cancelled) return;

        const sharedIds = parseSharedSampleIds(
          window.location.search,
          MAX_SAMPLES,
        );
        const shared = await loadSharedSelection(sharedIds);
        if (cancelled) return;

        setMaterials(materialList);
        setTotalSamples(sampleCount);
        setSelected(shared.samples);
        setMaterialId(
          (current) =>
            current ??
            shared.samples[0]?.summary.materialId ??
            materialList[0]?.id ??
            null,
        );
        if (shared.missingIds.length > 0) {
          const label =
            shared.missingIds.length === 1 ? "sample" : "samples";
          setNotice(
            `Could not load shared ${label}: ${shared.missingIds.join(", ")}.`,
          );
        }
        setStatus("ready");
      } catch (error) {
        if (cancelled) return;
        setFatalError(
          error instanceof Error ? error.message : "Could not initialise the database.",
        );
        setStatus("error");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (materialId === null) return;
    let cancelled = false;
    setSamplesLoading(true);
    fetchSamples(materialId)
      .then((sampleList) => {
        if (cancelled) return;
        setSamples(sampleList);
        setSampleId(sampleList[0]?.id ?? "");
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setNotice(
          error instanceof Error ? error.message : "Could not load the sample list.",
        );
      })
      .finally(() => {
        if (!cancelled) setSamplesLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [materialId]);

  const selectedIds = useMemo(
    () => new Set(selected.map((item) => item.summary.id)),
    [selected],
  );
  const canAdd =
    Boolean(sampleId) &&
    !selectedIds.has(sampleId) &&
    selected.length < MAX_SAMPLES &&
    !samplesLoading &&
    !adding;

  const handleAdd = useCallback(async () => {
    const summary = samples.find((sample) => sample.id === sampleId);
    if (!summary || selectedIds.has(summary.id) || selected.length >= MAX_SAMPLES) {
      return;
    }
    setAdding(true);
    setNotice(null);
    try {
      const bundle = await fetchSampleBundle(summary.id);
      setSelected((current) => {
        if (current.some((item) => item.summary.id === summary.id)) return current;
        if (current.length >= MAX_SAMPLES) return current;
        return withPalette([...current, { summary, bundle }]);
      });
    } catch (error) {
      setNotice(
        error instanceof Error ? error.message : "Could not load this sample.",
      );
    } finally {
      setAdding(false);
    }
  }, [selected.length, selectedIds, sampleId, samples]);

  const removeSample = useCallback((id: string) => {
    setSelected((current) =>
      withPalette(current.filter((sample) => sample.summary.id !== id)),
    );
  }, []);

  const selectedSampleIds = useMemo(
    () => selected.map((sample) => sample.summary.id),
    [selected],
  );

  const shareUrl = useMemo(
    () => buildShareUrl(window.location.href, selectedSampleIds),
    [selectedSampleIds],
  );

  useEffect(() => {
    if (status !== "ready") return;
    const nextUrl = buildShareUrl(window.location.href, selectedSampleIds);
    if (nextUrl !== window.location.href) {
      window.history.replaceState(null, "", nextUrl);
    }
  }, [status, selectedSampleIds]);

  const closeShare = useCallback(() => setShareOpen(false), []);

  if (status === "loading") {
    return (
      <div className="loading-screen">
        <img
          className="brand-mark"
          src={LOGO_URL}
          alt=""
          aria-hidden="true"
        />
        <p>Loading the Matlodge database…</p>
        <span>The SQLite file is being opened locally in your browser.</span>
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="loading-screen error-screen">
        <div className="loading-mark">!</div>
        <h1>Matlodge could not start</h1>
        <p>{fatalError}</p>
        <span>
          If you are running the project locally, run <code>npm run db:build</code>{" "}
          first.
        </span>
      </div>
    );
  }

  const materialName =
    materials.find((material) => material.id === materialId)?.formulation ?? "";
  const sampleCountForMaterial = samples.length;

  return (
    <div className="app-shell">
      <header className="site-header">
        <div className="brand">
          <img
            className="brand-mark"
            src={LOGO_URL}
            alt=""
            aria-hidden="true"
          />
          <div>
            <p className="brand-kicker">Optical phase-change materials database</p>
            <h1>Matlodge</h1>
            <p className="brand-subtitle">
              Refractive-index explorer for phase-change materials
            </p>
          </div>
        </div>
        <div className="header-stats" aria-label="Database summary">
          <div>
            <strong>{materials.length}</strong>
            <span>materials</span>
          </div>
          <div>
            <strong>{totalSamples}</strong>
            <span>samples with data</span>
          </div>
        </div>
      </header>

      <main>
        <SampleSelector
          materials={materials}
          samples={samples}
          materialId={materialId}
          sampleId={sampleId}
          samplesLoading={samplesLoading}
          adding={adding}
          canAdd={canAdd}
          onMaterialChange={(id) => {
            setMaterialId(id);
            setSampleId("");
          }}
          onSampleChange={setSampleId}
          onAdd={handleAdd}
        />

        {notice && (
          <div className="notice" role="alert">
            <span>{notice}</span>
            <button type="button" onClick={() => setNotice(null)} aria-label="Dismiss">
              ×
            </button>
          </div>
        )}

        <SelectedSamples
          selected={selected}
          maxSamples={MAX_SAMPLES}
          onRemove={removeSample}
          onClear={() => setSelected([])}
        />

        <section className="explorer-section" aria-labelledby="explorer-heading">
          <div className="section-heading explorer-heading">
            <div>
              <p className="eyebrow">Phase response</p>
              <h2 id="explorer-heading">Optical properties</h2>
              {materialName && selected.length > 0 && (
                <p className="section-note">
                  Comparing {selected.length} sample
                  {selected.length === 1 ? "" : "s"} across the database
                  {sampleCountForMaterial > 0
                    ? ` · ${sampleCountForMaterial} ${formatFormula(materialName)} samples available`
                    : ""}
                </p>
              )}
            </div>
            <div className="plot-controls">
              <div className="unit-toggle" role="group" aria-label="X-axis units">
                {(["nm", "eV"] as const).map((unit) => (
                  <button
                    key={unit}
                    type="button"
                    className={
                      xUnit === unit ? "unit-option is-active" : "unit-option"
                    }
                    aria-pressed={xUnit === unit}
                    onClick={() => setXUnit(unit)}
                  >
                    {unit}
                  </button>
                ))}
              </div>
              <label className="toggle">
                <input
                  type="checkbox"
                  checked={logX}
                  onChange={(event) => setLogX(event.target.checked)}
                />
                <span className="toggle-track" aria-hidden="true" />
                Log {xUnit === "nm" ? "λ" : "E"} axis
              </label>
              <button
                type="button"
                className="share-button"
                onClick={() => setShareOpen(true)}
                aria-haspopup="dialog"
              >
                <svg
                  viewBox="0 0 24 24"
                  width="14"
                  height="14"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="M4 12v7a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-7" />
                  <polyline points="16 6 12 2 8 6" />
                  <line x1="12" y1="2" x2="12" y2="15" />
                </svg>
                Share
              </button>
            </div>
          </div>

          {selected.length === 0 ? (
            <div className="empty-state">
              <div className="empty-art" aria-hidden="true">
                <span />
                <span />
                <span />
                <span />
              </div>
              <div>
                <h3>Select a sample to begin</h3>
                <p>
                  Choose a material and sample above, then add it. A comparison
                  will appear as four linked plots: n, k, Δn and Δk.
                </p>
                <p className="empty-hint">
                  Solid lines show crystalline data; dashed lines show amorphous
                  data. Add more samples to overlay additional colours.
                </p>
              </div>
            </div>
          ) : (
            <OpticalPlotGrid selected={selected} logX={logX} xUnit={xUnit} />
          )}
        </section>

        <SampleDetails selected={selected} />
      </main>

      <footer className="site-footer">
        <p className="funding-note">
          Proyecto PID2025-169188NA-I00 financiado por
        </p>
        <img
          className="funding-logo"
          src={`${import.meta.env.BASE_URL}miciu-aei.jpg`}
          alt="Ministerio de Ciencia, Innovación y Universidades y Agencia Estatal de Investigación"
          width={1200}
          height={294}
        />
      </footer>

      {shareOpen && (
        <ShareDialog
          url={shareUrl}
          sampleCount={selected.length}
          onClose={closeShare}
        />
      )}
    </div>
  );
}
