const SAMPLE_PARAM = /^s(\d+)$/;

/**
 * Build a shareable URL whose query string encodes the selected sample ids as
 * `s01`, `s02`, ... in display order.
 */
export function buildShareUrl(baseUrl: string, sampleIds: string[]): string {
  const url = new URL(baseUrl);
  url.search = "";
  url.hash = "";
  sampleIds.forEach((id, index) => {
    url.searchParams.set(`s${String(index + 1).padStart(2, "0")}`, id);
  });
  return url.toString();
}

/**
 * Read `s01`, `s02`, ... parameters from a query string, in numeric order.
 * Duplicates are ignored and at most `maxSamples` ids are returned.
 */
export function parseSharedSampleIds(
  search: string,
  maxSamples: number,
): string[] {
  if (!Number.isFinite(maxSamples) || maxSamples < 1) return [];

  const params = new URLSearchParams(search);
  const entries: Array<{ position: number; id: string }> = [];
  for (const [key, value] of params.entries()) {
    const match = SAMPLE_PARAM.exec(key);
    if (!match) continue;
    const id = value.trim();
    if (!id) continue;
    entries.push({ position: Number(match[1]), id });
  }
  entries.sort((a, b) => a.position - b.position);

  const seen = new Set<string>();
  const ids: string[] = [];
  for (const entry of entries) {
    if (seen.has(entry.id)) continue;
    seen.add(entry.id);
    ids.push(entry.id);
    if (ids.length >= maxSamples) break;
  }
  return ids;
}
