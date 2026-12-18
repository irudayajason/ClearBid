// Generates TypeScript types from contracts/schemas. Never edit src/contracts/generated.ts by hand.
import { compileFromFile } from "json-schema-to-typescript";
import { readdirSync, writeFileSync, mkdirSync } from "node:fs";
import { join, resolve } from "node:path";

const dir = resolve(import.meta.dirname, "../../../contracts/schemas");
const out = resolve(import.meta.dirname, "../src/contracts");
mkdirSync(out, { recursive: true });
const parts = ["// GENERATED from contracts/schemas by scripts/gen-types.mjs. Do not edit.\n"];
const seen = new Set();
for (const f of readdirSync(dir).filter((f) => f.endsWith(".schema.json")).sort()) {
  const ts = await compileFromFile(join(dir, f), { cwd: dir, bannerComment: "", additionalProperties: false, declareExternallyReferenced: true });
  // Referenced schemas are emitted once per file that uses them; keep the first declaration only.
  for (const block of ts.split(/\n(?=export )/)) {
    const name = block.match(/^export (?:interface|type) (\w+)/)?.[1];
    if (name && seen.has(name)) continue;
    if (name) seen.add(name);
    parts.push(block.trim() + "\n");
  }
}
writeFileSync(join(out, "generated.ts"), parts.join("\n"));
console.log(`types for ${seen.size} declarations written`);
