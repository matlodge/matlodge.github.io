import initSqlJs, { type Database, type SqlValue } from "sql.js";
import wasmUrl from "sql.js/dist/sql-wasm.wasm?url";
import type {
  Curve,
  DatasetSummary,
  DatasetWithCurve,
  MaterialSummary,
  SampleBundle,
  SampleMetadata,
  SampleSummary,
  WavelengthRange,
} from "../types";
import { computeDelta } from "./delta";

let databasePromise: Promise<Database> | null = null;

async function openDatabase(): Promise<Database> {
  const SQL = await initSqlJs({
    locateFile: () => wasmUrl,
    useOldExtensionFunctions: false,
  });
  const response = await fetch(`${import.meta.env.BASE_URL}data/matlodge.sqlite`);
  if (!response.ok) {
    throw new Error(
      `Could not load the Matlodge database (${response.status} ${response.statusText}).`,
    );
  }
  const bytes = new Uint8Array(await response.arrayBuffer());
  return new SQL.Database(bytes);
}

export function getDatabase(): Promise<Database> {
  if (!databasePromise) {
    databasePromise = openDatabase();
  }
  return databasePromise;
}

function queryRows<T extends Record<string, unknown>>(
  database: Database,
  sql: string,
  params: SqlValue[] = [],
): T[] {
  const statement = database.prepare(sql);
  try {
    if (params.length > 0) statement.bind(params);
    const rows: T[] = [];
    while (statement.step()) {
      rows.push(statement.getAsObject() as T);
    }
    return rows;
  } finally {
    statement.free();
  }
}

function asNumber(value: unknown): number {
  return typeof value === "number" ? value : Number(value);
}

function asNullableString(value: unknown): string | null {
  return value === null || value === undefined || value === "" ? null : String(value);
}

function asNullableNumber(value: unknown): number | null {
  return value === null || value === undefined || value === "" ? null : asNumber(value);
}

function asNullableBoolean(value: unknown): boolean | null {
  if (value === null || value === undefined || value === "") return null;
  return Boolean(value);
}

export async function fetchMaterials(): Promise<MaterialSummary[]> {
  const database = await getDatabase();
  return queryRows<{
    id: number;
    formulation: string;
    sample_count: number;
  }>(
    database,
    `
      SELECT m.id, m.formulation, COUNT(s.sample_id) AS sample_count
      FROM material m
      JOIN sample s ON s.material_id = m.id
      GROUP BY m.id, m.formulation
      ORDER BY m.formulation COLLATE NOCASE
    `,
  ).map((row) => ({
    id: asNumber(row.id),
    formulation: String(row.formulation),
    sampleCount: asNumber(row.sample_count),
  }));
}

export async function fetchSampleCount(): Promise<number> {
  const database = await getDatabase();
  const rows = queryRows<{ count: number }>(
    database,
    "SELECT COUNT(*) AS count FROM sample",
  );
  return rows.length > 0 ? asNumber(rows[0].count) : 0;
}

type SampleSummaryRow = {
  sample_id: string;
  material_id: number;
  formulation: string;
  source_doi: string;
  source_title: string;
  first_author: string | null;
  publication_year: number | null;
  has_amorphous: number;
  has_crystalline: number;
  dataset_count: number;
  amor_min: number | null;
  amor_max: number | null;
  cryst_min: number | null;
  cryst_max: number | null;
};

const SAMPLE_SUMMARY_SELECT = `
  SELECT
    s.sample_id,
    s.material_id,
    m.formulation,
    s.source_doi,
    src.title AS source_title,
    src.first_author,
    src.publication_year,
    EXISTS(
      SELECT 1
      FROM refractive_index_dataset d
      JOIN phase p ON p.id = d.phase_id
      WHERE d.sample_id = s.sample_id AND p.code = 'AMORPHOUS'
    ) AS has_amorphous,
    EXISTS(
      SELECT 1
      FROM refractive_index_dataset d
      JOIN phase p ON p.id = d.phase_id
      WHERE d.sample_id = s.sample_id AND p.code = 'CRYSTALLINE'
    ) AS has_crystalline,
    (
      SELECT COUNT(*)
      FROM refractive_index_dataset d
      WHERE d.sample_id = s.sample_id
    ) AS dataset_count,
    (
      SELECT MIN(o.lambda_nm)
      FROM optical_data_point o
      JOIN refractive_index_dataset d ON d.id = o.dataset_id
      JOIN phase p ON p.id = d.phase_id
      WHERE d.sample_id = s.sample_id AND p.code = 'AMORPHOUS'
    ) AS amor_min,
    (
      SELECT MAX(o.lambda_nm)
      FROM optical_data_point o
      JOIN refractive_index_dataset d ON d.id = o.dataset_id
      JOIN phase p ON p.id = d.phase_id
      WHERE d.sample_id = s.sample_id AND p.code = 'AMORPHOUS'
    ) AS amor_max,
    (
      SELECT MIN(o.lambda_nm)
      FROM optical_data_point o
      JOIN refractive_index_dataset d ON d.id = o.dataset_id
      JOIN phase p ON p.id = d.phase_id
      WHERE d.sample_id = s.sample_id AND p.code = 'CRYSTALLINE'
    ) AS cryst_min,
    (
      SELECT MAX(o.lambda_nm)
      FROM optical_data_point o
      JOIN refractive_index_dataset d ON d.id = o.dataset_id
      JOIN phase p ON p.id = d.phase_id
      WHERE d.sample_id = s.sample_id AND p.code = 'CRYSTALLINE'
    ) AS cryst_max
  FROM sample s
  JOIN material m ON m.id = s.material_id
  JOIN source src ON src.doi = s.source_doi
`;

function mapSampleSummary(row: SampleSummaryRow): SampleSummary {
  return {
    id: String(row.sample_id),
    materialId: asNumber(row.material_id),
    material: String(row.formulation),
    sourceDoi: String(row.source_doi),
    sourceTitle: String(row.source_title),
    firstAuthor: asNullableString(row.first_author),
    publicationYear: asNullableNumber(row.publication_year),
    hasAmorphous: Boolean(row.has_amorphous),
    hasCrystalline: Boolean(row.has_crystalline),
    datasetCount: asNumber(row.dataset_count),
    amorphousRange: toRange(row.amor_min, row.amor_max),
    crystallineRange: toRange(row.cryst_min, row.cryst_max),
  };
}

function compareSampleSummaries(a: SampleSummary, b: SampleSummary): number {
  const parseCode = (id: string): [number, string] => {
    const match = /_(\d+[A-Za-z]?)$/.exec(id);
    if (!match) return [Number.MAX_SAFE_INTEGER, id];
    return [Number.parseInt(match[1], 10), match[1]];
  };
  const [numberA, codeA] = parseCode(a.id);
  const [numberB, codeB] = parseCode(b.id);
  if (numberA !== numberB) return numberA - numberB;
  if (codeA !== codeB) return codeA.localeCompare(codeB);
  return a.id.localeCompare(b.id);
}

export async function fetchSamples(materialId: number): Promise<SampleSummary[]> {
  const database = await getDatabase();
  return queryRows<SampleSummaryRow>(
    database,
    `${SAMPLE_SUMMARY_SELECT} WHERE s.material_id = ?`,
    [materialId],
  )
    .map(mapSampleSummary)
    .sort(compareSampleSummaries);
}

/**
 * Load summaries for specific sample ids, preserving the requested order.
 * Ids that do not exist in the database are omitted.
 */
export async function fetchSampleSummaries(
  sampleIds: string[],
): Promise<SampleSummary[]> {
  if (sampleIds.length === 0) return [];
  const database = await getDatabase();
  const placeholders = sampleIds.map(() => "?").join(", ");
  const rows = queryRows<SampleSummaryRow>(
    database,
    `${SAMPLE_SUMMARY_SELECT} WHERE s.sample_id IN (${placeholders})`,
    sampleIds,
  ).map(mapSampleSummary);
  const byId = new Map(rows.map((sample) => [sample.id, sample]));
  return sampleIds
    .map((id) => byId.get(id))
    .filter((sample): sample is SampleSummary => sample !== undefined);
}

function toRange(min: unknown, max: unknown): WavelengthRange | null {
  const low = asNullableNumber(min);
  const high = asNullableNumber(max);
  return low !== null && high !== null && high > low ? { min: low, max: high } : null;
}

function pickAmorphous(datasets: DatasetSummary[]): DatasetSummary | null {
  return (
    datasets.find((dataset) => dataset.phase === "AMORPHOUS") ?? null
  );
}

function pickCrystalline(datasets: DatasetSummary[]): DatasetSummary | null {
  return (
    datasets.find((dataset) => dataset.phase === "CRYSTALLINE") ?? null
  );
}

function loadCurves(
  database: Database,
  datasetIds: number[],
): Map<number, Curve> {
  const curves = new Map<number, Curve>();
  if (datasetIds.length === 0) return curves;

  const placeholders = datasetIds.map(() => "?").join(", ");
  const rows = queryRows<{
    dataset_id: number;
    lambda_nm: number;
    n: number;
    k: number;
  }>(
    database,
    `
      SELECT dataset_id, lambda_nm, n, k
      FROM optical_data_point
      WHERE dataset_id IN (${placeholders})
      ORDER BY dataset_id, lambda_nm
    `,
    datasetIds,
  );

  for (const row of rows) {
    const datasetId = asNumber(row.dataset_id);
    let curve = curves.get(datasetId);
    if (!curve) {
      curve = { lambda: [], n: [], k: [] };
      curves.set(datasetId, curve);
    }
    curve.lambda.push(asNumber(row.lambda_nm));
    curve.n.push(asNumber(row.n));
    curve.k.push(asNumber(row.k));
  }
  return curves;
}

export async function fetchSampleBundle(sampleId: string): Promise<SampleBundle> {
  const database = await getDatabase();
  const sampleRows = queryRows<{
    sample_id: string;
    formulation: string;
    source_doi: string;
    source_title: string;
    first_author: string | null;
    publication_year: number | null;
    extraction_method: string;
    measurement_method: string | null;
    fitting_model: string | null;
    has_fitting_parameters: number | null;
    pcm_thickness: string | null;
    notes: string | null;
    deposition_method: string | null;
    capping_material: string | null;
    capping_thickness: string | null;
  }>(
    database,
    `
      SELECT
        s.sample_id,
        m.formulation,
        s.source_doi,
        src.title AS source_title,
        src.first_author,
        src.publication_year,
        em.code AS extraction_method,
        mm.name AS measurement_method,
        fm.name AS fitting_model,
        s.has_fitting_parameters,
        s.pcm_thickness,
        s.notes,
        dm.name AS deposition_method,
        cl.material AS capping_material,
        cl.thickness AS capping_thickness
      FROM sample s
      JOIN material m ON m.id = s.material_id
      JOIN source src ON src.doi = s.source_doi
      JOIN extraction_method em ON em.id = s.extraction_method_id
      LEFT JOIN measurement_method mm ON mm.id = s.measurement_method_id
      LEFT JOIN fitting_model fm ON fm.id = s.fitting_model_id
      LEFT JOIN deposition_method dm ON dm.id = s.deposition_method_id
      LEFT JOIN capping_layer cl ON cl.sample_id = s.sample_id
      WHERE s.sample_id = ?
    `,
    [sampleId],
  );
  if (sampleRows.length === 0) {
    throw new Error(`Sample ${sampleId} was not found in the database.`);
  }
  const row = sampleRows[0];
  const sourceDoi = String(row.source_doi);
  const sample: SampleMetadata = {
    id: String(row.sample_id),
    material: String(row.formulation),
    sourceDoi,
    sourceTitle: String(row.source_title),
    sourceLink: `https://doi.org/${sourceDoi}`,
    firstAuthor: asNullableString(row.first_author),
    publicationYear: asNullableNumber(row.publication_year),
    extractionMethod: String(row.extraction_method),
    measurementMethod: asNullableString(row.measurement_method),
    fittingModel: asNullableString(row.fitting_model),
    hasFittingParameters: asNullableBoolean(row.has_fitting_parameters),
    pcmThickness: asNullableString(row.pcm_thickness),
    notes: asNullableString(row.notes),
    depositionMethod: asNullableString(row.deposition_method),
    cappingMaterial: asNullableString(row.capping_material),
    cappingThickness: asNullableString(row.capping_thickness),
  };

  const datasets = queryRows<{
    id: number;
    phase: string;
    source_file: string;
  }>(
    database,
    `
      SELECT
        d.id,
        p.code AS phase,
        d.source_file
      FROM refractive_index_dataset d
      JOIN phase p ON p.id = d.phase_id
      WHERE d.sample_id = ?
      ORDER BY p.code
    `,
    [sampleId],
  ).map<DatasetSummary>((dataset) => ({
    id: asNumber(dataset.id),
    phase: dataset.phase === "CRYSTALLINE" ? "CRYSTALLINE" : "AMORPHOUS",
    sourceFile: String(dataset.source_file),
  }));

  const amorphousSummary = pickAmorphous(datasets);
  const crystallineSummary = pickCrystalline(datasets);
  const selectedDatasets = [amorphousSummary, crystallineSummary].filter(
    (dataset): dataset is DatasetSummary => dataset !== null,
  );
  const curves = loadCurves(
    database,
    selectedDatasets.map((dataset) => dataset.id),
  );

  const withCurve = (
    dataset: DatasetSummary | null,
  ): DatasetWithCurve | null => {
    if (!dataset) return null;
    const curve = curves.get(dataset.id);
    return curve ? { ...dataset, curve } : null;
  };

  const amorphous = withCurve(amorphousSummary);
  const crystalline = withCurve(crystallineSummary);
  const delta =
    amorphous && crystalline
      ? computeDelta(amorphous.curve, crystalline.curve)
      : null;

  return {
    sample,
    datasets,
    amorphous,
    crystalline,
    delta,
  };
}
