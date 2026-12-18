// The tender page itself, the main thing on screen (redesign 17 Nov 2026). Shows any page of a document with pdf.js;
// when a requirement is selected, its evidence box is drawn on its page. Coordinates are PDF points, top-left origin.
import { useEffect, useRef, useState } from "react";
import * as pdfjs from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;

type Box = [number, number, number, number];
type Props = {
  url: string | null;
  page: number;
  onPage: (page: number) => void;
  highlight?: { page: number; bbox: Box | null } | null;
  title?: string;
};

export function DocumentViewer({ url, page, onPage, highlight, title }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const frame = useRef<HTMLDivElement>(null);
  const [doc, setDoc] = useState<pdfjs.PDFDocumentProxy | null>(null);
  const [size, setSize] = useState({ width: 595, height: 842 });
  const [zoom, setZoom] = useState(1);
  const [width, setWidth] = useState(700);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const el = frame.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setWidth(Math.max(280, e.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    setDoc(null);
    setError(null);
    if (!url) return;
    let cancelled = false;
    const task = pdfjs.getDocument({ url, withCredentials: true });
    task.promise.then((d) => !cancelled && setDoc(d)).catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
      task.destroy();
    };
  }, [url]);

  const scale = (width / size.width) * zoom;
  // Only one render may draw on the canvas at a time: a new page, width or zoom cancels the one in progress
  // (overlapping renders corrupt the canvas transform and draw the page mirrored).
  const rendering = useRef<pdfjs.RenderTask | null>(null);
  useEffect(() => {
    if (!doc || !canvas.current) return;
    let cancelled = false;
    const n = Math.min(Math.max(page, 1), doc.numPages);
    (async () => {
      const pg = await doc.getPage(n);
      if (cancelled || !canvas.current) return;
      const base = pg.getViewport({ scale: 1 });
      setSize({ width: base.width, height: base.height });
      if (rendering.current) {
        rendering.current.cancel();
        await rendering.current.promise.catch(() => undefined);
      }
      if (cancelled || !canvas.current) return;
      const vp = pg.getViewport({ scale: (width / base.width) * zoom * (window.devicePixelRatio || 1) });
      const c = canvas.current;
      c.width = vp.width;
      c.height = vp.height;
      const task = pg.render({ canvasContext: c.getContext("2d")!, viewport: vp });
      rendering.current = task;
      await task.promise;
      if (rendering.current === task) rendering.current = null;
      setError(null);
    })().catch((e: Error) => {
      if (!cancelled && e?.name !== "RenderingCancelledException") setError(e.message);
    });
    return () => { cancelled = true; rendering.current?.cancel(); };
  }, [doc, page, width, zoom]);

  const pages = doc?.numPages;
  const box = highlight && highlight.page === page ? highlight.bbox : null;
  return (
    <section className="viewer" aria-label="Document page">
      <div className="viewer-bar">
        <span className="viewer-title" title={title}>{title ?? "No document selected"}</span>
        <div className="pager">
          <button className="quiet" onClick={() => onPage(page - 1)} disabled={page <= 1} aria-label="Previous page">‹</button>
          <span className="num">Page {page}{pages ? ` of ${pages}` : ""}</span>
          <button className="quiet" onClick={() => onPage(page + 1)} disabled={!!pages && page >= pages} aria-label="Next page">›</button>
          <button className="quiet" onClick={() => setZoom((z) => Math.max(0.6, +(z - 0.2).toFixed(1)))} aria-label="Zoom out">−</button>
          <button className="quiet" onClick={() => setZoom((z) => Math.min(2.4, +(z + 0.2).toFixed(1)))} aria-label="Zoom in">+</button>
        </div>
      </div>
      <div className="viewer-frame" ref={frame}>
        {error && <p className="error">Could not show the page: {error}</p>}
        {!url ? (
          <p className="viewer-empty">Choose a document on the left, or a requirement on the right, to read its page here.</p>
        ) : (
          <div className="sheet" style={{ width: size.width * scale, height: size.height * scale }}>
            <canvas ref={canvas} style={{ width: size.width * scale, height: size.height * scale }} />
            {box && (
              <div className="highlight" data-testid="highlight"
                style={{ left: box[0] * scale, top: box[1] * scale, width: (box[2] - box[0]) * scale, height: (box[3] - box[1]) * scale }} />
            )}
          </div>
        )}
      </div>
    </section>
  );
}
