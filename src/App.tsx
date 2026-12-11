import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AboutDialog } from "./components/AboutDialog";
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
const REPO_URL = "https://github.com/matlodge/matlodge.github.io";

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
  const [aboutOpen, setAboutOpen] = useState(false);
  // Sample to preselect in the selector after restoring a share link. It is
  // consumed once so later material changes keep the default first sample.
  const pendingSampleId = useRef<string | null>(null);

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
        pendingSampleId.current = shared.samples[0]?.summary.id ?? null;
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
        const pending = pendingSampleId.current;
        pendingSampleId.current = null;
        const preferred =
          pending && sampleList.some((sample) => sample.id === pending)
            ? pending
            : null;
        setSampleId(preferred ?? sampleList[0]?.id ?? "");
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
  const closeAbout = useCallback(() => setAboutOpen(false), []);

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
            <h1>Matlodge</h1>
            <p className="brand-subtitle">
              Refractive-index explorer for phase-change materials
            </p>
          </div>
        </div>
        <div className="header-meta">
          <div className="header-stats" aria-label="Database summary">
            <div>
              <strong>{materials.length}</strong>
              <span>materials</span>
            </div>
            <div>
              <strong>{totalSamples}</strong>
              <span>samples</span>
            </div>
          </div>
          <a
            className="header-meta-button"
            href={REPO_URL}
            target="_blank"
            rel="noopener noreferrer"
          >
            <svg
              viewBox="0 0 24 24"
              width="16"
              height="16"
              fill="currentColor"
              aria-hidden="true"
            >
              <path d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.531 1.032 1.531 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0 1 12 6.844a9.59 9.59 0 0 1 2.504.337c1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.203 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.31.678.921.678 1.856 0 1.34-.012 2.42-.012 2.75 0 .267.18.58.688.482A10.02 10.02 0 0 0 22 12.017C22 6.484 17.522 2 12 2Z" />
            </svg>
            Code &amp; Data
          </a>
          <button
            type="button"
            className="header-meta-button"
            onClick={() => setAboutOpen(true)}
            aria-haspopup="dialog"
          >
            <svg
              viewBox="0 0 24 24"
              width="16"
              height="16"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <circle cx="12" cy="12" r="10" />
              <line x1="12" y1="16" x2="12" y2="11" />
              <line x1="12" y1="8" x2="12.01" y2="8" />
            </svg>
            About
          </button>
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
              <h2 id="explorer-heading">Optical properties</h2>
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
                className="header-action-button"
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

      {aboutOpen && <AboutDialog repoUrl={REPO_URL} onClose={closeAbout} />}
    </div>
  );
}
