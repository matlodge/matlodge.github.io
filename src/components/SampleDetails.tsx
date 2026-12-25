import { useCallback, useState } from "react";
import type { SelectedSample } from "../types";
import { sourceCitation } from "../lib/citation";
import { formatFormula } from "../lib/formula";
import { DownloadDialog } from "./DownloadDialog";

interface SampleDetailsProps {
  selected: SelectedSample[];
}

const EXTRACTION_LABELS: Record<string, string> = {
  DIGITIZED: "Digitized",
  REPOSITORY: "Repository",
  FROM_AUTHOR: "From author",
  GENERATED_FROM_MODEL: "Generated from model",
  SUPPLEMENTARY_MATERIAL: "Supplementary material",
};

function valueOrFallback(value: string | null | undefined): string {
  return value && value.trim() ? value : "Not reported";
}

function extractionLabel(value: string | null | undefined): string {
  if (!value) return "Not reported";
  return EXTRACTION_LABELS[value] ?? value;
}

function cappingLayer(sample: SelectedSample["bundle"]["sample"]): string {
  if (!sample.cappingMaterial) return "None / not reported";
  const thickness = sample.cappingThickness;
  if (!thickness) return sample.cappingMaterial;
  // The raw text often already names the material ("100-atomic-layer Al2O3 film").
  return thickness.toLowerCase().includes(sample.cappingMaterial.toLowerCase())
    ? thickness
    : `${thickness} ${sample.cappingMaterial}`;
}

function detailValue(sample: SelectedSample): {
  extraction: string;
  measurement: string;
  fittingModel: string;
  fittingParameters: string;
  deposition: string;
} {
  const metadata = sample.bundle.sample;
  const hasParameters = metadata.hasFittingParameters;
  return {
    extraction: extractionLabel(metadata.extractionMethod),
    measurement: valueOrFallback(metadata.measurementMethod),
    fittingModel: valueOrFallback(metadata.fittingModel),
    fittingParameters:
      hasParameters === null
        ? "Not reported"
        : hasParameters
          ? "Available"
          : "Not available",
    deposition: valueOrFallback(metadata.depositionMethod),
  };
}

export function SampleDetails({ selected }: SampleDetailsProps) {
  const [downloadOpen, setDownloadOpen] = useState(false);
  const closeDownload = useCallback(() => setDownloadOpen(false), []);

  if (selected.length === 0) return null;

  return (
    <section className="details-section" aria-labelledby="details-heading">
      <div className="section-heading">
        <div>
          <h2 id="details-heading">Sample details</h2>
        </div>
        <button
          type="button"
          className="header-action-button"
          onClick={() => setDownloadOpen(true)}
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
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="7 10 12 15 17 10" />
            <line x1="12" y1="15" x2="12" y2="3" />
          </svg>
          Download data
        </button>
      </div>
      <div className="details-grid">
        {selected.map((sample) => {
          const values = detailValue(sample);
          return (
            <article className="detail-card" key={sample.summary.id}>
              <div className="detail-card-header">
                <i
                  className="color-dot"
                  style={{ backgroundColor: sample.color }}
                  aria-hidden="true"
                />
                <div>
                  <h3>{sample.summary.id}</h3>
                  <p>{formatFormula(sample.summary.material)}</p>
                </div>
              </div>

              <p className="source-title">
                {sample.bundle.sample.sourceTitle}
                {(() => {
                  const citation = sourceCitation(
                    sample.bundle.sample.firstAuthor,
                    sample.bundle.sample.publicationYear,
                  );
                  return citation ? ` · ${citation}` : null;
                })()}
              </p>
              <a
                className="doi-link"
                href={sample.bundle.sample.sourceLink}
                target="_blank"
                rel="noreferrer"
              >
                {sample.bundle.sample.sourceDoi} ↗
              </a>

              <dl className="detail-list">
                <div>
                  <dt>Extraction</dt>
                  <dd>{values.extraction}</dd>
                </div>
                <div>
                  <dt>Measurement</dt>
                  <dd>{values.measurement}</dd>
                </div>
                <div>
                  <dt>Fitting model</dt>
                  <dd>{values.fittingModel}</dd>
                </div>
                <div>
                  <dt>Fitting parameters</dt>
                  <dd>{values.fittingParameters}</dd>
                </div>
                <div>
                  <dt>Deposition</dt>
                  <dd>{values.deposition}</dd>
                </div>
                <div>
                  <dt>PCM thickness</dt>
                  <dd>{sample.bundle.sample.pcmThickness ?? "Not reported"}</dd>
                </div>
                <div>
                  <dt>Capping layer</dt>
                  <dd>{cappingLayer(sample.bundle.sample)}</dd>
                </div>
              </dl>

              {sample.bundle.sample.notes?.trim() && (
                <p className="sample-notes">{sample.bundle.sample.notes}</p>
              )}
            </article>
          );
        })}
      </div>

      {downloadOpen && (
        <DownloadDialog selected={selected} onClose={closeDownload} />
      )}
    </section>
  );
}
