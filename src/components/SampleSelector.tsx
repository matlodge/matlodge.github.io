import type { MaterialSummary, SampleSummary } from "../types";
import { sourceCitation } from "../lib/citation";
import { formatFormula } from "../lib/formula";
import { commonRange, formatLambdaRange } from "../lib/units";

interface SampleSelectorProps {
  materials: MaterialSummary[];
  samples: SampleSummary[];
  materialId: number | null;
  sampleId: string;
  samplesLoading: boolean;
  adding: boolean;
  canAdd: boolean;
  onMaterialChange: (materialId: number) => void;
  onSampleChange: (sampleId: string) => void;
  onAdd: () => void;
}

export function SampleSelector({
  materials,
  samples,
  materialId,
  sampleId,
  samplesLoading,
  adding,
  canAdd,
  onMaterialChange,
  onSampleChange,
  onAdd,
}: SampleSelectorProps) {
  return (
    <section className="selector-card" aria-labelledby="selector-heading">
      <h2 id="selector-heading">Add a sample to the comparison</h2>

      <div className="selector-controls">
        <label className="field">
          <span className="field-label">Material</span>
          <select
            value={materialId ?? ""}
            onChange={(event) => onMaterialChange(Number(event.target.value))}
            disabled={materials.length === 0}
          >
            {materials.map((material) => (
              <option key={material.id} value={material.id}>
                {formatFormula(material.formulation)} ({material.sampleCount}{" "}
                {material.sampleCount === 1 ? "sample" : "samples"})
              </option>
            ))}
          </select>
        </label>

        <label className="field field-sample">
          <span className="field-label">Sample</span>
          <select
            value={sampleId}
            onChange={(event) => onSampleChange(event.target.value)}
            disabled={samplesLoading || samples.length === 0}
          >
            {samples.map((sample) => {
              const citation = sourceCitation(
                sample.firstAuthor,
                sample.publicationYear,
              );
              const range = formatLambdaRange(
                commonRange(sample.amorphousRange, sample.crystallineRange),
              );
              const label = [sample.id, citation, range]
                .filter((part): part is string => Boolean(part))
                .join(" · ");
              return (
                <option key={sample.id} value={sample.id}>
                  {label}
                </option>
              );
            })}
          </select>
        </label>

        <button
          className="add-button"
          type="button"
          onClick={onAdd}
          disabled={!canAdd || adding}
        >
          {adding ? "Adding…" : "Add sample"}
        </button>
      </div>

      {sampleId && (() => {
        const selected = samples.find((sample) => sample.id === sampleId);
        const citation = selected
          ? sourceCitation(selected.firstAuthor, selected.publicationYear)
          : null;
        return (
          <p className="selected-source">
            <span className="source-label">Source</span>
            {selected?.sourceDoi ? (
              <a
                className="source-line-title"
                href={`https://doi.org/${selected.sourceDoi}`}
                target="_blank"
                rel="noreferrer"
              >
                {selected.sourceTitle}
              </a>
            ) : (
              <span className="source-line-title">
                {selected?.sourceTitle ?? "Unknown source"}
              </span>
            )}
            {citation && <span className="source-line-citation">{citation}</span>}
          </p>
        );
      })()}
    </section>
  );
}
