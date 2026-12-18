// Tiny PDF writer for the browser test (mirrors intelligence/tests/pdfgen.py): each page is a list of text lines.
// The test uploads a synthetic GeM-like bid built here, so no real tender document enters git.
function esc(s: string) {
  return s.replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
}

export function makePdf(pages: string[][]): Buffer {
  const objs: string[] = ["<< /Type /Catalog /Pages 2 0 R >>", "", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"];
  const kids: number[] = [];
  for (const lines of pages) {
    const body = lines.length ? "BT /F1 11 Tf 14 TL 72 760 Td " + lines.map((l) => `(${esc(l)}) Tj T*`).join(" ") + " ET" : "";
    objs.push(`<< /Length ${Buffer.byteLength(body)} >>\nstream\n${body}\nendstream`);
    const content = objs.length;
    objs.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents ${content} 0 R >>`);
    kids.push(objs.length);
  }
  objs[1] = `<< /Type /Pages /Kids [${kids.map((k) => `${k} 0 R`).join(" ")}] /Count ${kids.length} >>`;
  let out = "%PDF-1.4\n";
  const offsets: number[] = [];
  objs.forEach((o, i) => {
    offsets.push(Buffer.byteLength(out));
    out += `${i + 1} 0 obj\n${o}\nendobj\n`;
  });
  const xref = Buffer.byteLength(out);
  out += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n` + offsets.map((o) => `${String(o).padStart(10, "0")} 00000 n \n`).join("");
  out += `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(out, "latin1");
}

export function gemLikeBid(tag: string): Buffer {
  const filler = Array.from({ length: 10 }, (_, i) => `Clause ${i + 1}: the bidder shall submit document ${100 + i} before the deadline (${tag}).`);
  return makePdf([[`Bid Number: GEM/2026/B/1234567 Dated: 01-11-2026`, "EMD Amount 50000", ...filler]]);
}
