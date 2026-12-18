// What each evidence-reference verification value means, in plain words (evidence-reference.schema.json).
const VERIFY_LABEL: Record<string, string> = {
  verbatim: "Quote found exactly on the page",
  normalized: "Quote found after ignoring spacing and case",
  ocr_fuzzy: "Close match on a scanned page: check carefully",
  human: "Confirmed by a reviewer",
  unverified: "Quote NOT found on the page: do not rely on it",
};

export function verificationLabel(v: string): string {
  return VERIFY_LABEL[v] ?? v;
}
