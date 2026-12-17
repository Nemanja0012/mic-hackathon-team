// Ties the frames listed in a metadata file to the images of a zip, by the same rules as the server
// (server/app/frameset.py), so the upload step can say what is wrong before anything is sent.
//   - a frame may be a string, or an object whose file name is under "file", "filename", "path", "image", "png" or "name"
//   - a name may use Windows separators, a leading ./, be relative to the metadata file or to the zip root, differ in case,
//     or be given by its tail when that is unique
//   - frames without a file name are matched by number ("03_....png", "003.png"): the frame's "frame" or "index" field, else its
//     position; failing that, by order when the folder holds exactly one image per frame
const FILE_KEYS = ["file", "filename", "path", "image", "png", "name"];
const IMAGE = /\.(png|jpe?g|bmp)$/i;
const dirOf = (n) => n.slice(0, n.lastIndexOf("/") + 1);
const baseOf = (n) => n.slice(n.lastIndexOf("/") + 1);
const natural = (a, b) => a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" });
const isInt = (v) => Number.isInteger(v) && typeof v === "number";

function findFile(value, base, files, lower) {
  let v = value.trim().replace(/\\/g, "/");
  while (v.startsWith("./")) v = v.slice(2);
  for (const c of [base + v, v]) if (files.has(c)) return c;
  for (const c of [base + v, v]) if (lower.has(c.toLowerCase())) return lower.get(c.toLowerCase());
  const tail = [...files].filter((f) => f.startsWith(base) && f.endsWith("/" + baseOf(v)));
  return tail.length === 1 ? tail[0] : base + v;
}

// The folder that holds the frames when the metadata does not name them: frames/ next to the metadata file if it has
// images, else the folder (the metadata's own or one below) whose image count fits best.
function pickPool(base, images, n) {
  const pools = new Map();
  for (const f of images) {
    if (!f.startsWith(base)) continue;
    const rel = f.slice(base.length);
    if ((rel.match(/\//g) || []).length <= 1) {
      const d = dirOf(rel);
      if (!pools.has(d)) pools.set(d, []);
      pools.get(d).push(f);
    }
  }
  if (!pools.size) return { folder: "", pool: [] };
  for (const [folder, pool] of pools) if (folder.toLowerCase() === "frames/") return { folder, pool };
  const folders = [...pools.keys()].sort((a, b) => (pools.get(a).length < n) - (pools.get(b).length < n)
    || Math.abs(pools.get(a).length - n) - Math.abs(pools.get(b).length - n) || (a < b ? -1 : 1));
  return { folder: folders[0], pool: pools.get(folders[0]) };
}

/**
 * frames: the "frames" list of the metadata, path: the metadata file's name in the zip, names: every file name in the zip.
 * Returns { rows: [{ k, frame, file }], error, where }: one row per frame in the list (file is the zip entry it was matched to,
 * or null), and `error` is the server's complaint when frames without file names cannot all be matched.
 */
export function matchFrames(frames, path, names) {
  const base = dirOf(path);
  const files = new Set(names), lower = new Map(names.map((n) => [n.toLowerCase(), n]));
  const images = names.filter((n) => IMAGE.test(n)).sort(natural);
  const rows = frames.map((raw, k) => {
    const frame = typeof raw === "string" ? { file: raw } : raw && typeof raw === "object" ? raw : {};
    const named = FILE_KEYS.map((key) => frame[key]).find((v) => typeof v === "string" && v.trim());
    return { k, frame, file: named !== undefined ? findFile(named, base, files, lower) : null, unnamed: named === undefined };
  });
  const todo = rows.filter((r) => r.unnamed);
  let error = null, where = null;
  if (todo.length) {
    const { folder, pool } = pickPool(base, images, rows.length);
    where = base + folder ? `'${base + folder}'` : "the top folder of the zip";
    if (!pool.length) {
      error = `The metadata lists ${rows.length} frames but the zip holds no images next to it. Put the frame images (PNG or JPEG) in a 'frames' folder beside ${baseOf(path)}.`;
    } else {
      const byIndex = new Map(), twice = new Set();
      for (const f of pool) {
        const head = baseOf(f).match(/^(\d+)(?!\d)/);
        if (head) { const k = Number(head[1]); if (byIndex.has(k)) twice.add(k); byIndex.set(k, f); }
      }
      const wanted = new Map(todo.map((r) => [r.k, isInt(r.frame.frame) ? r.frame.frame : isInt(r.frame.index) ? r.frame.index : r.k]));
      if ([...wanted.values()].every((k) => byIndex.has(k) && !twice.has(k))) {
        for (const r of todo) r.file = byIndex.get(wanted.get(r.k));
      } else if (pool.length === rows.length) {
        const ordered = [...pool].sort(natural);
        for (const r of todo) r.file = ordered[r.k];
      } else {
        // Same complaint as the server, plus which frames have no image. Frames whose number does match are still linked.
        const absent = todo.filter((r) => !byIndex.has(wanted.get(r.k)) || twice.has(wanted.get(r.k)));
        for (const r of todo) if (!absent.includes(r)) r.file = byIndex.get(wanted.get(r.k));
        const clash = [...twice].some((k) => [...wanted.values()].includes(k)) ? ` Two images start with the number ${Math.min(...twice)}.` : "";
        const nums = absent.slice(0, 4).map((r) => `frame ${r.k + 1} (number ${wanted.get(r.k)})`).join(", ");
        error = `The metadata lists ${rows.length} frames without file names, and they cannot be matched to the ${pool.length} image(s) in ${where}.${clash}`
          + ` No image for ${nums}${absent.length > 4 ? ", …" : ""}. Give every frame a "file" entry, or name the images by frame number (00_..., 01_..., one per frame).`;
      }
    }
  }
  return { rows, error, where };
}

/** The working distance of a frame in mm, read as the server does: wd_mm (or wd_um, wd_m), else from a file name like "03_wd5.8229mm.png". */
export function wdMm(frame, file) {
  for (const [key, scale] of [["wd_mm", 1], ["working_distance_mm", 1], ["wd", 1], ["wd_um", 1e-3], ["wd_m", 1e3]]) {
    if (key in frame) { const v = Number(frame[key]); return Number.isFinite(v) ? v * scale : null; }
  }
  const hit = file && baseOf(file).match(/wd[_-]?(\d+(?:\.\d+)?)\s*mm/i);
  return hit ? Number(hit[1]) : null;
}

/** The first usable metadata file among the zip's JSON entries (same order as the server: shallow first, meta.json first). */
export function frameDocs(docs) {
  const list = Object.entries(docs).map(([path, doc]) => [path, Array.isArray(doc) && doc.length && doc.every((x) => x && typeof x === "object") ? { frames: doc } : doc])
    .filter(([, d]) => d && typeof d === "object" && Array.isArray(d.frames) && d.frames.length)
    .sort(([a], [b]) => (a.split("/").length - b.split("/").length) || ((baseOf(a).toLowerCase() !== "meta.json") - (baseOf(b).toLowerCase() !== "meta.json")) || natural(a, b));
  return list.map(([path, meta]) => ({ path, meta }));
}
