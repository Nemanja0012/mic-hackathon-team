// The PDF report of a finished run and the export of its result files to a folder on this computer.
// No dependency: a small PDF writer (standard Helvetica fonts, JPEG images) and the browser's own
// folder picker (File System Access API, Chrome and Edge).

const PAGE_W = 595.28, PAGE_H = 841.89, MARGIN = 48;
const enc = new TextEncoder();

// Standard PDF fonts only cover Latin-1. Anything else becomes "?", and brackets and backslashes are escaped.
function pdfString(s) {
  let out = "";
  for (const ch of String(s)) {
    const c = ch.codePointAt(0);
    if (ch === "(" || ch === ")" || ch === "\\") out += "\\" + ch;
    else if (c >= 32 && c <= 126) out += ch;
    else if (c >= 160 && c <= 255) out += "\\" + c.toString(8).padStart(3, "0");
    else out += "?";
  }
  return "(" + out + ")";
}
const clip = (s, max) => (String(s).length > max ? String(s).slice(0, max - 3) + "..." : String(s));

class Pdf {
  constructor() {
    this.objs = [];                // each: Uint8Array of the object body
    this.pages = [];               // { ops: string[], images: Map(name -> objId) }
    this.reserve(4);               // 1 catalog, 2 page tree, 3 Helvetica, 4 Helvetica-Bold
  }
  reserve(n) { for (let i = 0; i < n; i++) this.objs.push(null); return this.objs.length - n + 1; }
  add(body) { this.objs.push(typeof body === "string" ? enc.encode(body) : body); return this.objs.length; }
  stream(dict, data) {
    return this.add(concat([enc.encode(`<< ${dict} /Length ${data.length} >>\nstream\n`), data, enc.encode("\nendstream")]));
  }
  addJpeg(jpeg) {
    return this.stream(`/Type /XObject /Subtype /Image /Width ${jpeg.w} /Height ${jpeg.h} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode`, jpeg.bytes);
  }
  newPage() { const p = { ops: [], images: new Map() }; this.pages.push(p); return p; }
  finish() {
    const pageIds = [];
    for (const p of this.pages) {
      const content = enc.encode(p.ops.join("\n"));
      const cid = this.stream("", content);
      const xo = [...p.images].map(([n, id]) => `/${n} ${id} 0 R`).join(" ");
      pageIds.push(this.add(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${PAGE_W} ${PAGE_H}] /Contents ${cid} 0 R /Resources << /Font << /F1 3 0 R /F2 4 0 R >> /XObject << ${xo} >> >> >>`));
    }
    this.objs[0] = enc.encode("<< /Type /Catalog /Pages 2 0 R >>");
    this.objs[1] = enc.encode(`<< /Type /Pages /Kids [${pageIds.map((i) => i + " 0 R").join(" ")}] /Count ${pageIds.length} >>`);
    this.objs[2] = enc.encode("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>");
    this.objs[3] = enc.encode("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>");
    const parts = [enc.encode("%PDF-1.4\n")];
    const offsets = [];
    let pos = parts[0].length;
    this.objs.forEach((body, i) => {
      const head = enc.encode(`${i + 1} 0 obj\n`), tail = enc.encode("\nendobj\n");
      offsets.push(pos);
      parts.push(head, body, tail);
      pos += head.length + body.length + tail.length;
    });
    let xref = `xref\n0 ${this.objs.length + 1}\n0000000000 65535 f \n`;
    for (const o of offsets) xref += String(o).padStart(10, "0") + " 00000 n \n";
    xref += `trailer\n<< /Size ${this.objs.length + 1} /Root 1 0 R >>\nstartxref\n${pos}\n%%EOF\n`;
    parts.push(enc.encode(xref));
    return concat(parts);
  }
}

function concat(chunks) {
  const out = new Uint8Array(chunks.reduce((n, c) => n + c.length, 0));
  let o = 0;
  for (const c of chunks) { out.set(c, o); o += c.length; }
  return out;
}

// Drawing helpers: y is measured from the bottom of the page, as in PDF.
const text = (p, x, y, s, size = 10, bold = false, gray = 0) =>
  p.ops.push(`BT ${gray} g /${bold ? "F2" : "F1"} ${size} Tf ${x.toFixed(2)} ${y.toFixed(2)} Td ${pdfString(s)} Tj ET`);
const rect = (p, x, y, w, h, gray) => p.ops.push(`${gray} g ${x.toFixed(2)} ${y.toFixed(2)} ${w.toFixed(2)} ${h.toFixed(2)} re f`);
const rule = (p, y) => p.ops.push(`0.8 G 0.5 w ${MARGIN} ${y.toFixed(2)} m ${PAGE_W - MARGIN} ${y.toFixed(2)} l S`);

// Loads an image URL and returns it as a JPEG (the PDF stores JPEG data as it is). Large maps are scaled down.
async function loadJpeg(url, maxW = 1400) {
  const res = await fetch(url);
  if (!res.ok) throw new Error("Could not load " + url.split("/").slice(-1)[0].split("?")[0] + " (" + res.status + ").");
  const bmp = await createImageBitmap(await res.blob());
  const k = Math.min(1, maxW / bmp.width);
  const w = Math.round(bmp.width * k), h = Math.round(bmp.height * k);
  const canvas = document.createElement("canvas");
  canvas.width = w; canvas.height = h;
  const g = canvas.getContext("2d");
  g.fillStyle = "#fff"; g.fillRect(0, 0, w, h);
  g.drawImage(bmp, 0, 0, w, h);
  const blob = await new Promise((r) => canvas.toBlob(r, "image/jpeg", 0.92));
  return { bytes: new Uint8Array(await blob.arrayBuffer()), w, h };
}

const niceLength = (nm) => { const p = 10 ** Math.floor(Math.log10(nm)); const f = nm / p; return (f >= 5 ? 5 : f >= 2 ? 2 : 1) * p; };
const lengthLabel = (nm) => (nm >= 1000 ? nm / 1000 + " µm" : nm + " nm");

/**
 * Builds the PDF. groups: [{title, rows: [[name, value]]}] (the quality report table).
 * images: [{title, url, scale?: {pixelNm, imageWidth}}] (empty for runs with no maps). Returns a Uint8Array.
 */
export async function buildReportPdf({ title, runId, groups, images = [] }) {
  const pdf = new Pdf();
  let p = pdf.newPage();
  let y = PAGE_H - MARGIN;
  text(p, MARGIN, y - 14, title, 20, true);
  text(p, MARGIN, y - 30, "Run " + runId, 9, false, 0.4);
  text(p, MARGIN, y - 42, "Created " + new Date().toLocaleString("en-GB"), 9, false, 0.4);
  y -= 66;

  const COL2 = MARGIN + 210, ROW = 15;
  const header = () => {
    text(p, MARGIN + 6, y - 11, "Parameter", 10, true);
    text(p, COL2, y - 11, "Value", 10, true);
    y -= ROW; rule(p, y + 2); y -= 2;
  };
  header();
  for (const g of groups) {
    if (y < MARGIN + ROW * 3) { p = pdf.newPage(); y = PAGE_H - MARGIN; header(); }
    rect(p, MARGIN, y - ROW + 3, PAGE_W - 2 * MARGIN, ROW, 0.93);
    text(p, MARGIN + 6, y - 9, g.title, 10, true);
    y -= ROW;
    for (const [k, v] of g.rows) {
      if (y < MARGIN + ROW) { p = pdf.newPage(); y = PAGE_H - MARGIN; header(); }
      text(p, MARGIN + 6, y - 9, clip(k, 36), 10);
      text(p, COL2, y - 9, clip(v, 52), 10);
      y -= ROW;
      rule(p, y + 3);
    }
  }

  if (images.length) {
    // The maps, two by two, on their own page.
    const loaded = await Promise.all(images.map(async (im) => ({ ...im, jpeg: await loadJpeg(im.url) })));
    p = pdf.newPage();
    text(p, MARGIN, PAGE_H - MARGIN - 14, "Result maps", 16, true);
    const gap = 16, cellW = (PAGE_W - 2 * MARGIN - gap) / 2;
    const rowH = (PAGE_H - 2 * MARGIN - 40) / 2;
    loaded.forEach((im, i) => {
      const col = i % 2, row = Math.floor(i / 2);
      const x = MARGIN + col * (cellW + gap);
      const top = PAGE_H - MARGIN - 40 - row * rowH;
      const w = cellW, h = Math.min(rowH - 34, w * im.jpeg.h / im.jpeg.w), dw = h === w * im.jpeg.h / im.jpeg.w ? w : h * im.jpeg.w / im.jpeg.h;
      const name = "Im" + i;
      p.images.set(name, pdf.addJpeg(im.jpeg));
      text(p, x, top - 10, im.title, 10, true);
      const iy = top - 18 - h;
      p.ops.push(`q ${dw.toFixed(2)} 0 0 ${h.toFixed(2)} ${x.toFixed(2)} ${iy.toFixed(2)} cm /${name} Do Q`);
      if (im.scale) {
        // Scale bar in the lower left corner of the picture: a dark bar under a white one, with a dark shadow behind the label.
        const nmPerPt = (im.scale.pixelNm * (im.scale.imageWidth || im.jpeg.w)) / dw;
        const nm = niceLength(nmPerPt * 70), len = nm / nmPerPt;
        rect(p, x + 7, iy + 9, len + 2, 5, 0);
        rect(p, x + 8, iy + 10, len, 3, 1);
        text(p, x + 8.4, iy + 17.4, lengthLabel(nm), 8, true, 0);
        text(p, x + 8, iy + 18, lengthLabel(nm), 8, true, 1);
      }
    });
  }
  return pdf.finish();
}

// ---- Export to a folder on this computer -------------------------------------------------------------------

export const canPickFolder = () => typeof window.showDirectoryPicker === "function";

/** Folder picker (needs a click). Returns the chosen directory handle, or null if the user cancels. */
export async function pickFolder() {
  try { return await window.showDirectoryPicker({ mode: "readwrite", id: "sem-results" }); }
  catch (e) { if (e && e.name === "AbortError") return null; throw e; }
}

/**
 * Writes the run into <chosen folder>/<runId>/: the PDF report, the result and diagnostics files, meta.json and
 * run.json. The recorded frames are inputs and are not copied. files: the run's file list (forward slashes).
 */
export async function exportRun(dir, { runId, files, urlOf, pdfBytes, onProgress = () => {} }) {
  const root = await dir.getDirectoryHandle(runId, { create: true });
  const wanted = files.filter((f) => f.startsWith("result/") || f.startsWith("diagnostics/") || f === "meta.json" || f === "run.json");
  const total = wanted.length + (pdfBytes ? 1 : 0);
  let done = 0, bytes = 0;
  const handleFor = async (path) => {
    const parts = path.split("/");
    let d = root;
    for (const part of parts.slice(0, -1)) d = await d.getDirectoryHandle(part, { create: true });
    return d.getFileHandle(parts.at(-1), { create: true });
  };
  if (pdfBytes) {
    const w = await (await handleFor("quality_report.pdf")).createWritable();
    await w.write(pdfBytes); await w.close();
    bytes += pdfBytes.length; onProgress(++done, total, "quality_report.pdf");
  }
  for (const path of wanted) {
    const res = await fetch(urlOf(path));
    if (!res.ok) throw new Error("Could not read " + path + " from the server (" + res.status + ").");
    const w = await (await handleFor(path)).createWritable();
    try { await res.body.pipeTo(w); } catch (e) { try { await w.abort(); } catch { /* already closed */ } throw e; }
    bytes += Number(res.headers.get("content-length")) || 0;
    onProgress(++done, total, path);
  }
  return { folder: dir.name + "/" + runId, files: done, bytes };
}

export function downloadBytes(bytes, name, type = "application/pdf") {
  const url = URL.createObjectURL(new Blob([bytes], { type }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
