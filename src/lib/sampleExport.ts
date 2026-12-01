import type {
  Curve,
  DatasetSummary,
  DatasetWithCurve,
  SelectedSample,
} from "../types";
import { sourceCitation } from "./citation";
import { formatFormula } from "./formula";
import { buildShareUrl } from "./share";
import { createZip, type ZipEntry } from "./zip";

const SITE_URL = "https://matlodge.github.io/";

const EXTRACTION_LABELS: Record<string, string> = {
  DIGITIZED: "Digitized",
  REPOSITORY: "Repository",
  FROM_AUTHOR: "From author",
  GENERATED_FROM_MODEL: "Generated from model",
  SUPPLEMENTARY_MATERIAL: "Supplementary material",
};

export type ExportPhase = "amorphous" | "crystalline";

export interface SampleDataFile {
  name: string;
  phase: ExportPhase;
  dataset: DatasetWithCurve;
}

export interface SampleArchive {
  blob: Blob;
  filename: string;
  folder: string;
  readme: string;
}

function pad(value: number): string {
  return String(value).padStart(2, "0");
}

function textOrFallback(value: string | null | undefined): string {
  return value && value.trim() ? value : "Not reported";
}

function extractionLabel(value: string | null | undefined): string {
  if (!value) return "Not reported";
  return EXTRACTION_LABELS[value] ?? value;
}

function thicknessLabel(value: number | null, text: string | null): string {
  if (value !== null) return `${value} nm`;
  return text ?? "Not reported";
}

function cappingLayerLabel(sample: SelectedSample["bundle"]["sample"]): string {
  if (!sample.cappingMaterial) return "None / not reported";
  if (sample.cappingThicknessNm !== null) {
    return `${sample.cappingThicknessNm} nm ${sample.cappingMaterial}`;
  }
  const text = sample.cappingThicknessText;
  if (!text) return sample.cappingMaterial;
  return text.toLowerCase().includes(sample.cappingMaterial.toLowerCase())
    ? text
    : `${text} ${sample.cappingMaterial}`;
}

function fittingParametersLabel(value: boolean | null): string {
  if (value === null) return "Not reported";
  return value ? "Available" : "Not available";
}

function phaseLabel(dataset: DatasetSummary): string {
  return dataset.phase === "AMORPHOUS" ? "amorphous" : "crystalline";
}

function variantLabel(dataset: DatasetSummary): string {
  return dataset.variant === "base" ? "" : ` (${dataset.variant})`;
}

function datasetDescription(dataset: DatasetWithCurve): string {
  return [
    phaseLabel(dataset),
    dataset.variant === "base" ? null : `variant ${dataset.variant}`,
    `extraction: ${extractionLabel(dataset.extractionMethod)}`,
    `measurement: ${textOrFallback(dataset.measurementMethod)}`,
    `fitting model: ${textOrFallback(dataset.fittingModel)}`,
    `fitting parameters: ${fittingParametersLabel(dataset.hasFittingParameters)}`,
  ]
    .filter((part): part is string => Boolean(part))
    .join("; ");
}

function safeFilePart(value: string): string {
  return value.replace(/[^A-Za-z0-9._-]+/g, "_") || "sample";
}

function datasetFileName(sampleId: string, phase: ExportPhase): string {
  return `${safeFilePart(sampleId)}_${phase === "amorphous" ? "amorph" : "cryst"}.txt`;
}

export function sampleDataFiles(sample: SelectedSample): SampleDataFile[] {
  const files: SampleDataFile[] = [];
  if (sample.bundle.amorphous) {
    files.push({
      name: datasetFileName(sample.summary.id, "amorphous"),
      phase: "amorphous",
      dataset: sample.bundle.amorphous,
    });
  }
  if (sample.bundle.crystalline) {
    files.push({
      name: datasetFileName(sample.summary.id, "crystalline"),
      phase: "crystalline",
      dataset: sample.bundle.crystalline,
    });
  }
  return files;
}

function curveToTsv(curve: Curve): string {
  const lines = ["lambda\tn\tk"];
  const count = Math.min(curve.lambda.length, curve.n.length, curve.k.length);
  for (let index = 0; index < count; index += 1) {
    lines.push(`${curve.lambda[index]}\t${curve.n[index]}\t${curve.k[index]}`);
  }
  return `${lines.join("\n")}\n`;
}

function archiveBaseName(timestamp: Date): string {
  const day = `${timestamp.getFullYear()}-${pad(timestamp.getMonth() + 1)}-${pad(
    timestamp.getDate(),
  )}`;
  const time = `${pad(timestamp.getHours())}-${pad(timestamp.getMinutes())}-${pad(
    timestamp.getSeconds(),
  )}`;
  return `madloge-samples-${day}_${time}`;
}

function timestampLabel(timestamp: Date): string {
  const day = `${timestamp.getFullYear()}-${pad(timestamp.getMonth() + 1)}-${pad(
    timestamp.getDate(),
  )}`;
  const time = `${pad(timestamp.getHours())}:${pad(timestamp.getMinutes())}:${pad(
    timestamp.getSeconds(),
  )}`;
  return `${day} ${time}`;
}

function missingPhaseNote(sample: SelectedSample): string | null {
  const hasAmorphous = sample.bundle.amorphous !== null;
  const hasCrystalline = sample.bundle.crystalline !== null;
  if (hasAmorphous && hasCrystalline) return null;
  if (!hasAmorphous && !hasCrystalline) {
    return "No optical datasets are available for this sample.";
  }
  return `Note: no ${hasAmorphous ? "crystalline" : "amorphous"} dataset is available for this sample, so only the ${hasAmorphous ? "amorphous" : "crystalline"} file is included.`;
}

function buildReadme(
  selected: SelectedSample[],
  folder: string,
  timestamp: Date,
): string {
  const shareUrl = buildShareUrl(
    SITE_URL,
    selected.map((sample) => sample.summary.id),
  );
  const lines: string[] = [
    "# Matlodge sample data",
    "",
    `Downloaded: ${timestampLabel(timestamp)}`,
    `Samples: ${selected.length}`,
    "",
    "Open this selection in Matlodge:",
    "",
    shareUrl,
    "",
    "## Archive contents",
    "",
    "Each `.txt` file is a tab-separated table with the columns `lambda` (wavelength in nm), `n`, and `k`.",
    "",
  ];

  for (const sample of selected) {
    for (const file of sampleDataFiles(sample)) {
      lines.push(
        `- \`${file.name}\` — \`${sample.summary.id}\`, ${file.phase} dataset`,
      );
    }
  }

  lines.push(
    "",
    "## Provenance",
    "",
  );

  for (const sample of selected) {
    const metadata = sample.bundle.sample;
    const files = sampleDataFiles(sample);
    lines.push(
      `### ${sample.summary.id} — ${formatFormula(sample.summary.material)}`,
      "",
      `- **Source:** ${metadata.sourceTitle}`,
    );

    const citation = sourceCitation(
      metadata.firstAuthor,
      metadata.publicationYear,
    );
    if (citation) lines.push(`- **Citation:** ${citation}`);
    if (metadata.sourceDoi) {
      lines.push(
        metadata.sourceLink
          ? `- **DOI:** [${metadata.sourceDoi}](${metadata.sourceLink})`
          : `- **DOI:** ${metadata.sourceDoi}`,
      );
    }

    lines.push(
      `- **Deposition method:** ${textOrFallback(metadata.depositionMethod)}`,
      `- **PCM thickness:** ${thicknessLabel(
        metadata.pcmThicknessNm,
        metadata.pcmThicknessText,
      )}`,
      `- **Capping layer:** ${cappingLayerLabel(metadata)}`,
      "",
    );

    const missingPhase = missingPhaseNote(sample);
    if (missingPhase) lines.push("", missingPhase);

    if (sample.bundle.alternates.length > 0) {
      const alternates = sample.bundle.alternates
        .map((dataset) => `${phaseLabel(dataset)}${variantLabel(dataset)}`)
        .join(", ");
      lines.push(
        "",
        `Additional datasets available in Matlodge but not included in this archive: ${alternates}.`,
      );
    }

    lines.push("");
  }

  lines.push(
    "---",
    "",
    `Generated by Matlodge: ${shareUrl}`,
    "",
  );

  return lines.join("\n");
}

export function createSampleArchive(
  selected: SelectedSample[],
  timestamp = new Date(),
): SampleArchive {
  const folder = archiveBaseName(timestamp);
  const dataEntries: ZipEntry[] = [];

  for (const sample of selected) {
    for (const file of sampleDataFiles(sample)) {
      dataEntries.push({
        name: `${folder}/${file.name}`,
        data: curveToTsv(file.dataset.curve),
      });
    }
  }

  const readme = buildReadme(selected, folder, timestamp);
  const entries: ZipEntry[] = [
    { name: `${folder}/`, data: "" },
    { name: `${folder}/README.md`, data: readme },
    ...dataEntries,
  ];

  return {
    blob: createZip(entries, timestamp),
    filename: `${folder}.zip`,
    folder,
    readme,
  };
}

export function downloadSampleArchive(
  selected: SelectedSample[],
  timestamp = new Date(),
): void {
  const { blob, filename } = createSampleArchive(selected, timestamp);
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
