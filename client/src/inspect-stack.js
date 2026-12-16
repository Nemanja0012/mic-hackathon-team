import { unzipSync } from "three/examples/jsm/libs/fflate.module.js";

export async function inspectStack(file, kind, signal, progress) {
  if (file.size > 500 * 1024 ** 2) throw Error("Choose a ZIP up to 500 MB.");
  const bytes = new Uint8Array(await file.arrayBuffer());
  signal.throwIfAborted();
  let files;
  try {
    let size = 0;
    files = unzipSync(bytes, { filter(entry) {
      if (!/\.(png|jpe?g|json)$/i.test(entry.name)) return false;
      size += entry.originalSize;
      if (size > 1024 ** 3) throw Error();
      return true;
    } });
  } catch { throw Error("Cannot read this ZIP. Check the archive and its size."); }
  const names = Object.keys(files).filter(n => /^(?:[^/]+\/)?meta\.json$/.test(n));
  if (names.length !== 1) throw Error("Choose one frame set with a single meta.json at the root or one folder down.");
  const prefix = names[0].slice(0, -9);
  let m;
  try { m = JSON.parse(new TextDecoder().decode(files[names[0]])); } catch { throw Error("meta.json is not valid JSON."); }
  m = normalizeMeta(m, Object.keys(files), prefix);
  const s2 = kind === "s2";
  const expected = s2 ? "focus_stack" : "tilt_series";
  if (m?.kind !== expected || (m.task && !String(m.task).toLowerCase().startsWith(kind)))
    throw Error("This task requires a " + expected.replace("_", " ") + ". Check the S2 / S3 tab.");
  if (!Array.isArray(m.frames) || m.frames.length < 2) throw Error("At least two frames are required.");
  const wds = m.frames.map(f => f?.wd_mm);
  if (s2 && (wds.some(v => !Number.isFinite(v) || v <= 0) || new Set(wds).size < 2))
    throw Error("Each frame needs a positive WD in mm. Use at least two different distances.");
  const urls = [];
  const cleanup = () => urls.forEach(url => URL.revokeObjectURL(url));
  signal.addEventListener("abort", cleanup, { once: true });
  try {
    let size = m.image_size;
    for (const [i, f] of m.frames.entries()) {
      signal.throwIfAborted();
      const data = files[prefix + f?.file];
      if (!data || typeof f.file !== "string" || /(^\/|\\|:|(^|\/)\.\.(\/|$))/.test(f.file))
        throw Error("Missing or invalid frame " + (i + 1) + ". Check meta.json.");
      const url = URL.createObjectURL(new Blob([data], { type: /\.png$/i.test(f.file) ? "image/png" : "image/jpeg" }));
      urls.push(url);
      const img = new Image();
      img.src = url;
      try { await img.decode(); } catch { throw Error("Cannot decode frame " + (i + 1)); }
      size ??= [img.naturalWidth, img.naturalHeight];
      if (size[0] !== img.naturalWidth || size[1] !== img.naturalHeight)
        throw Error("Frame " + (i + 1) + " has dimensions inconsistent with the stack.");
      progress(i + 1, m.frames.length);
    }
    return { meta: m, size, wds, urls };
  } catch (e) { cleanup(); throw e; }
}

// Also accept the challenge export (the up2 sample sets): no kind, no frames[].file, image_px.
// Mirrors normalize_meta in server/app/pipeline.py.
export function normalizeMeta(meta, names, prefix = "") {
  if (!meta || typeof meta !== "object" || Array.isArray(meta)) return meta;
  const m = { ...meta };
  const task = String(m.task || "").toLowerCase().slice(0, 2);
  const kinds = { s2: "focus_stack", s3: "tilt_series" };
  if (!("kind" in m) && kinds[task]) m.kind = kinds[task];
  if (!("image_size" in m) && Array.isArray(m.image_px)) m.image_size = m.image_px;
  if (Array.isArray(m.frames) && m.frames.some(f => f && typeof f === "object" && !("file" in f))) {
    const byIndex = new Map(), seen = new Set();
    for (const n of names) {
      if (!n.startsWith(prefix) || !/\.(png|jpe?g)$/i.test(n)) continue;
      const rel = n.slice(prefix.length);
      const cut = rel.lastIndexOf("/");
      const folder = cut < 0 ? "" : rel.slice(0, cut), base = rel.slice(cut + 1);
      const head = /^(\d+)_/.exec(base);
      if ((folder !== "" && folder !== "frames") || !head) continue;
      const k = Number(head[1]);
      if (seen.has(k)) byIndex.delete(k); else { seen.add(k); byIndex.set(k, rel); }
    }
    m.frames = m.frames.map((f, i) => {
      if (!f || typeof f !== "object" || "file" in f) return f;
      const idx = f.frame ?? i;
      return byIndex.has(idx) ? { ...f, file: byIndex.get(idx) } : f;
    });
  }
  return m;
}
