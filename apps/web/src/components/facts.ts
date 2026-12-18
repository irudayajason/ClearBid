// Key facts of a tender, read from the GeM bid's own fields (gem.* requirements, P3-02). Values are shown the Indian
// way (crore, lakh) and every fact keeps its requirement, so a click opens the page it came from.
import type { ExtractedRequirement } from "../contracts/generated";

export const FACTS: [string, string][] = [
  ["bid_number", "GeM bid number"], ["bid_end", "Bid closes"], ["bid_opening", "Bid opens"], ["emd_amount", "EMD (bid security)"],
  ["min_avg_turnover", "Minimum average turnover"], ["past_experience_years", "Past experience"], ["mse_relaxation", "MSE relaxation"],
  ["startup_relaxation", "Startup relaxation"], ["epbg_percent", "Performance guarantee (ePBG)"], ["offer_validity_days", "Bid validity"],
  ["contract_period", "Contract period"], ["organisation", "Buyer organisation"], ["item_category", "Item category"],
];

export function inr(rupees: number) {
  if (rupees >= 1e7) return `₹${+(rupees / 1e7).toFixed(2)} crore`;
  if (rupees >= 1e5) return `₹${+(rupees / 1e5).toFixed(2)} lakh`;
  return `₹${rupees.toLocaleString("en-IN")}`;
}

export function factValue(key: string, r: ExtractedRequirement): string {
  const n = r.normalized;
  if (r.modality === "not_stated" || !n) return "Not stated";
  const v = n.value as string | number;
  switch (key) {
    case "bid_end":
    case "bid_opening":
      return new Date(`${v}+05:30`).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", dateStyle: "medium", timeStyle: "short" });
    case "emd_amount":
      return inr(Number(v));
    case "min_avg_turnover":
      return inr(Number(v) * 1e5);
    case "past_experience_years":
      return `${v} years`;
    case "offer_validity_days":
      return `${v} days`;
    case "epbg_percent":
      return `${v}%`;
    default:
      return String(v);
  }
}

export function gemFacts(reqs: ExtractedRequirement[]) {
  const by = new Map(reqs.filter((r) => r.attribute?.startsWith("gem.")).map((r) => [r.attribute!.slice(4), r]));
  return FACTS.filter(([k]) => by.has(k)).map(([k, label]) => ({ key: k, label, item: by.get(k)!, value: factValue(k, by.get(k)!) }));
}
