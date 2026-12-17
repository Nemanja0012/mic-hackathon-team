// Preview of the images inside a zip the user chose, before anything is uploaded.
// The zip is read in the browser: only its table of contents and the thumbnails that scroll into view are read,
// so a zip of many large frames does not have to be loaded whole. No dependency: plain zip parsing plus the
// browser's own DecompressionStream for deflate.
import { matchFrames, wdMm, frameDocs } from "./framematch.js";
const MIME = { png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp", gif: "image/gif", bmp: "image/bmp" };
const extOf = (name) => (name.match(/\.([A-Za-z0-9]+)$/) || [])[1]?.toLowerCase() || "";

/** Reads the zip's table of contents. Returns {images, other, hasMeta}; images are {name, method, size, offset, csize}. */
export async function listZip(file) {
  const tailLen = Math.min(file.size, 65557);
  const tail = new DataView(await file.slice(file.size - tailLen).arrayBuffer());
  let eocd = -1;
  for (let i = tailLen - 22; i >= 0; i--) {
    if (tail.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
  }
  if (eocd < 0) throw new Error("This does not look like a zip file.");
  const total = tail.getUint16(eocd + 10, true);
  const cdSize = tail.getUint32(eocd + 12, true);
  const cdOffset = tail.getUint32(eocd + 16, true);
  if (total === 0xffff || cdSize === 0xffffffff || cdOffset === 0xffffffff) {
    throw new Error("This zip is too large to preview here (zip64). You can still upload it.");
  }
  const cd = new DataView(await file.slice(cdOffset, cdOffset + cdSize).arrayBuffer());
  const dec = new TextDecoder("utf-8");
  const images = [];
  const jsons = [];                  // JSON files that could be the metadata file
  let other = 0;
  let hasMeta = false;
  let p = 0;
  while (p + 46 <= cd.byteLength && cd.getUint32(p, true) === 0x02014b50) {
    const method = cd.getUint16(p + 10, true);
    const csize = cd.getUint32(p + 20, true);
    const size = cd.getUint32(p + 24, true);
    const nameLen = cd.getUint16(p + 28, true);
    const extraLen = cd.getUint16(p + 30, true);
    const commentLen = cd.getUint16(p + 32, true);
    const offset = cd.getUint32(p + 42, true);
    const name = dec.decode(new Uint8Array(cd.buffer, cd.byteOffset + p + 46, nameLen));
    p += 46 + nameLen + extraLen + commentLen;
    if (name.endsWith("/") || name.startsWith("__MACOSX/")) continue;
    if (name.toLowerCase().endsWith(".json")) {
      hasMeta = true;
      if (size <= 5 * 1048576 && !/(^|\/)\./.test(name)) jsons.push({ name, method, size, csize, offset });
    }
    if (MIME[extOf(name)]) images.push({ name, method, size, csize, offset });
    else other += 1;
  }
  images.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
  return { images, other, hasMeta, jsons };
}

/** Returns a Blob of one entry in the zip (an image, or a JSON file). */
export async function imageBlob(file, entry) {
  const head = new DataView(await file.slice(entry.offset, entry.offset + 30).arrayBuffer());
  if (head.getUint32(0, true) !== 0x04034b50) throw new Error("damaged zip entry");
  const start = entry.offset + 30 + head.getUint16(26, true) + head.getUint16(28, true);
  const raw = file.slice(start, start + entry.csize, MIME[extOf(entry.name)]);
  if (entry.method === 0) return raw;
  if (entry.method !== 8) throw new Error("unsupported compression");
  const out = await new Response(raw.stream().pipeThrough(new DecompressionStream("deflate-raw"))).blob();
  return new Blob([out], { type: MIME[extOf(entry.name)] });
}

/** Every small JSON file in the zip, parsed: { entry name: document }. Files that are not valid JSON are left out. */
async function readDocs(file, jsons) {
  const docs = {};
  for (const entry of jsons) {
    try { docs[entry.name] = JSON.parse((await (await imageBlob(file, entry)).text()).replace(/^\uFEFF/, "")); } catch { /* not JSON */ }
  }
  return docs;
}

const num = (v) => String(+Number(v).toFixed(5));

/** What meta.json says about one frame, as text: the working distance (S2) or tilt and rotation (S3). */
function detailOf(f, tilt, file) {
  const parts = [];
  if (tilt) {
    if (f.tilt_deg != null) parts.push("tilt " + num(f.tilt_deg) + "°");
    if (f.rot_deg != null) parts.push("rot " + num(f.rot_deg) + "°");
  }
  const wd = wdMm(f, file);
  if (wd != null) parts.push("WD " + num(wd) + " mm");
  return parts.join(" · ");
}

/**
 * Ties the images to the frames of the metadata (matched as the server matches them, see framematch.js). Images come back in
 * the file's frame order, then any image the file does not list. info maps an image name to {n, detail}; missing lists the
 * frames that have no image; error is the server's complaint when frames without file names cannot be matched.
 */
function linkImages(images, found, match) {
  const info = new Map(), missing = [], ordered = [];
  const byName = new Map(images.map((e) => [e.name, e]));
  const tilt = found.meta.kind === "tilt_series";
  for (const r of match.rows) {
    const e = r.file && byName.get(r.file);
    if (!e) { missing.push(r.unnamed ? "frame " + (r.k + 1) : r.file); continue; }
    if (info.has(e.name)) continue;                       // the same image listed twice: keep the first
    info.set(e.name, { n: r.k + 1, detail: detailOf(r.frame, tilt, r.file) });
    ordered.push(e);
  }
  const extra = images.filter((e) => !info.has(e.name));
  return { images: [...ordered, ...extra], info, missing, extra: extra.length, tilt, error: match.error };
}
/**
 * Renders the preview into `box` for `file`. Returns a function that frees the picture URLs (call it when the
 * file changes or the screen is left).
 */
export function showZipPreview(box, file, sel = { excluded: new Set(), onChange() {} }) {
  let alive = true;
  const urls = new Map(); // index -> object URL
  box.innerHTML = `<p class="hint">Reading the zip...</p>`;

  const urlOf = async (entries, i) => {
    if (!urls.has(i)) urls.set(i, URL.createObjectURL(await imageBlob(file, entries[i])));
    return urls.get(i);
  };

  listZip(file).then(async ({ images: found, other, hasMeta, jsons }) => {
    if (!alive) return;
    if (!found.length) {
      box.innerHTML = `<p class="hint">No PNG or JPG images found in this zip${other ? ` (${other} other file${other === 1 ? "" : "s"})` : ""}. TIFF frames cannot be shown by the browser, but they can still be uploaded.</p>`;
      return;
    }
    // Tie the images to meta.json: frame order, the working distance or tilt of each frame, and a check that they agree.
    const docs = await readDocs(file, jsons);
    if (!alive) return;
    // The first metadata file whose frames can all be matched (as the server picks it), else the first one with its problem.
    const names = [...found, ...jsons].map((e) => e.name);
    let metaFile = null, match = null, firstBad = null;
    for (const cand of frameDocs(docs)) {
      const m = matchFrames(cand.meta.frames, cand.path, names);
      if (!m.error) { metaFile = cand; match = m; break; }
      firstBad = firstBad || { cand, m };
    }
    if (!metaFile && firstBad) { metaFile = firstBad.cand; match = firstBad.m; }
    const link = metaFile ? linkImages(found, metaFile, match) : null;
    const images = link ? link.images : found;
    const meta = metaFile ? metaFile.meta : null;
    const mb = images.reduce((s, e) => s + e.size, 0) / 1048576;
    box.innerHTML = `
      <div class="zip-head">
        <strong>Preview</strong>
        <span class="hint">${images.length} image${images.length === 1 ? "" : "s"}, ${mb.toFixed(1)} MB unpacked${metaFile ? ", metadata: " + metaFile.path.split("/").pop() : hasMeta ? ", no frames list found in the JSON file" : ", no metadata file found"}</span>
        <span class="zip-count" id="zip-count" role="status"></span>
        <button type="button" class="btn small" id="zip-all">Select all</button>
        <button type="button" class="btn small" id="zip-none">Select none</button>
      </div>
      <div class="zip-meta" id="zip-meta"></div>
      <div class="zip-check" id="zip-check" role="status"></div>
      <div class="zip-grid"></div>
      <p class="hint">Tick the frames to use. Unticked frames are left out of the reconstruction and are not uploaded. Click an image to enlarge it; left and right arrow keys step through, Space ticks or unticks.</p>`;
    const grid = box.querySelector(".zip-grid");
    const figs = [];

    // What meta.json says about the whole set, and whether it agrees with the zip.
    const metaBox = box.querySelector("#zip-meta");
    if (meta) {
      const chips = [["task", meta.task], ["kind", meta.kind], ["detector", meta.detector],
        ["voltage", meta.kv != null ? meta.kv + " kV" : null],
        ["magnification", meta.mag != null ? Number(meta.mag).toLocaleString("en-US") + "×" : null],
        ["pixel size", meta.pixel_nm != null ? num(meta.pixel_nm) + " nm" : null],
        ["image size", Array.isArray(meta.image_size) ? meta.image_size.join(" × ") + " px" : null],
        ["frames listed", meta.frames.length]];
      for (const [k, v] of chips) {
        if (v == null || v === "") continue;
        const s = document.createElement("span");
        s.className = "zip-chip";
        s.innerHTML = "<b></b> <i></i>";
        s.querySelector("b").textContent = k;
        s.querySelector("i").textContent = v;
        metaBox.append(s);
      }
    }
    const msize = meta && Array.isArray(meta.image_size) && meta.image_size.length === 2 ? meta.image_size : null;
    const badSize = new Set();
    const plural = (n, one, many) => n + " " + (n === 1 ? one : many);
    function paintCheck() {
      const rows = [];
      if (!meta) rows.push(["warn", hasMeta ? "The JSON file has no list of frames, so the images cannot be matched to working distances or tilt angles."
        : "No metadata file found. The server needs a JSON file that lists the frames."]);
      else {
        const listed = images.length - link.extra;
        const dropped = !!(sel && sel.dropMissing > 0 && link.missing.length);
        if (dropped) rows.push(["ok", plural(link.missing.length, "frame without an image is", "frames without an image are") + " left out of the metadata in the copy that is uploaded. The zip is sent with " + plural(listed, "frame", "frames") + "."]);
        else if (link.error) rows.push(["bad", link.error]);
        else if (link.missing.length) rows.push(["bad", plural(link.missing.length, "frame is", "frames are") + " listed in the metadata but not in the zip: "
          + link.missing.slice(0, 4).join(", ") + (link.missing.length > 4 ? ", …" : "") + "."]);
        if (link.extra) rows.push(["warn", plural(link.extra, "image is", "images are") + " in the zip but not listed in the metadata (marked “not listed”). They are ignored."]);
        if (!dropped && !link.error && !link.missing.length && !link.extra) rows.push(["ok", "✓ All " + plural(listed, "image matches", "images match") + " the frames listed in the metadata."]);
        if (badSize.size) rows.push(["bad", plural(badSize.size, "image has", "images have") + " a different size than the metadata says (" + msize.join(" × ") + " px)."]);
      }
      const check = box.querySelector("#zip-check");
      check.innerHTML = "";
      for (const [cls, msg] of rows) {
        const d = document.createElement("div");
        d.className = "zip-note " + cls;
        d.textContent = msg;
        check.append(d);
      }
      if (meta && link.missing.length && sel && sel.setDrop) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "btn small zip-drop";
        b.textContent = sel.dropMissing > 0 ? "Undo: keep these frames in the metadata" : "Drop the " + plural(link.missing.length, "frame", "frames") + " without an image";
        b.addEventListener("click", () => { sel.setDrop(sel.dropMissing > 0 ? 0 : link.missing.length); paintCheck(); });
        check.append(b);
      }
    }
    paintCheck();
    // Sizes are compared as the thumbnails load, so only the images that were scrolled into view have been checked.
    function checkSize(i, im) {
      if (!msize || (im.naturalWidth === msize[0] && im.naturalHeight === msize[1])) return;
      badSize.add(i);
      figs[i].classList.add("bad-size");
      figs[i].querySelector("small").textContent = "size " + im.naturalWidth + " × " + im.naturalHeight + " px";
      paintCheck();
    }
    const detailAt = (i) => {
      const m = link && link.info.get(images[i].name);
      return m ? " · frame " + m.n + (m.detail ? " · " + m.detail : "") : link ? " · not listed in the metadata" : "";
    };
    // Switches one image on or off and updates the counter. Nothing is uploaded here.
    function setOn(i, on) {
      if (on) sel.excluded.delete(images[i].name); else sel.excluded.add(images[i].name);
      figs[i].classList.toggle("off", !on);
      figs[i].querySelector("input").checked = on;
      paintCount();
    }
    const isOn = (i) => !sel.excluded.has(images[i].name);
    function paintCount() {
      const n = images.filter((e) => !sel.excluded.has(e.name)).length;
      box.querySelector("#zip-count").textContent = n + " of " + images.length + " selected";
      box.querySelector("#zip-count").classList.toggle("none", n === 0);
      sel.onChange(n, images.length);
    }
    box.querySelector("#zip-all").onclick = () => images.forEach((_, i) => setOn(i, true));
    box.querySelector("#zip-none").onclick = () => images.forEach((_, i) => setOn(i, false));

    const io = new IntersectionObserver((hits) => {
      for (const h of hits) {
        if (!h.isIntersecting) continue;
        io.unobserve(h.target);
        const i = Number(h.target.dataset.i);
        urlOf(images, i).then((u) => {
          if (!alive) return;
          const im = h.target.querySelector("img");
          im.onload = () => checkSize(i, im);
          im.src = u;
        })
          .catch(() => { h.target.querySelector("figcaption").textContent += " (cannot be shown)"; });
      }
    }, { rootMargin: "200px" });

    images.forEach((e, i) => {
      const fig = document.createElement("figure");
      fig.className = "zip-thumb";
      fig.dataset.i = i;
      fig.tabIndex = 0;
      fig.innerHTML = `<label class="zip-pick" title="Use this frame"><input type="checkbox" aria-label="Use this frame" /></label><img alt="${e.name.replace(/"/g, "&quot;")}" /><figcaption></figcaption>`;
      const m = link && link.info.get(e.name);
      const cap = fig.querySelector("figcaption");
      cap.innerHTML = '<span class="nm"></span><small></small>';
      cap.querySelector(".nm").textContent = (m ? "#" + m.n + "  " : "") + e.name.split("/").pop();
      cap.querySelector("small").textContent = m ? m.detail : link ? "not listed" : "";
      if (link && !m) fig.classList.add("unlisted");
      const cb = fig.querySelector("input");
      cb.checked = !sel.excluded.has(e.name);
      fig.classList.toggle("off", !cb.checked);
      cb.onchange = () => setOn(i, cb.checked);
      fig.querySelector(".zip-pick").onclick = (ev) => ev.stopPropagation();
      fig.onclick = () => openLightbox(i);
      fig.onkeydown = (ev) => {
        if (ev.target !== fig) return;
        if (ev.key === "Enter") { ev.preventDefault(); openLightbox(i); }
        else if (ev.key === " ") { ev.preventDefault(); setOn(i, !isOn(i)); }
      };
      figs.push(fig);
      grid.appendChild(fig);
      io.observe(fig);
    });
    paintCount();

    let box2 = null;
    function openLightbox(start) {
      let i = start;
      box2 = document.createElement("div");
      box2.className = "lightbox";
      box2.setAttribute("role", "dialog");
      box2.setAttribute("aria-label", "Image preview");
      box2.innerHTML = `
        <button type="button" class="lb-close" aria-label="Close">&times;</button>
        <button type="button" class="lb-nav lb-prev" aria-label="Previous image">&#8249;</button>
        <img alt="" />
        <button type="button" class="lb-nav lb-next" aria-label="Next image">&#8250;</button>
        <button type="button" class="lb-use" aria-pressed="true"></button>
        <div class="lb-caption"></div>`;
      document.body.appendChild(box2);
      const img = box2.querySelector("img");
      const cap = box2.querySelector(".lb-caption");
      const use = box2.querySelector(".lb-use");
      const paintUse = () => {
        use.textContent = isOn(i) ? "Used (Space to leave out)" : "Left out (Space to use)";
        use.setAttribute("aria-pressed", String(isOn(i)));
        use.classList.toggle("off", !isOn(i));
      };
      use.onclick = () => { setOn(i, !isOn(i)); paintUse(); };
      async function show() {
        paintUse();
        cap.textContent = `${i + 1} of ${images.length}: ${images[i].name}${detailAt(i)}`;
        try { img.src = await urlOf(images, i); } catch (e) { cap.textContent += " (cannot be shown)"; }
      }
      const step = (d) => { i = (i + d + images.length) % images.length; show(); };
      const close = () => { document.removeEventListener("keydown", onKey); box2.remove(); box2 = null; };
      function onKey(ev) {
        if (ev.key === "Escape") close();
        else if (ev.key === "ArrowLeft") step(-1);
        else if (ev.key === "ArrowRight") step(1);
        else if (ev.key === " ") { ev.preventDefault(); use.click(); }
      }
      document.addEventListener("keydown", onKey);
      box2.onclick = (ev) => { if (ev.target === box2) close(); };
      box2.querySelector(".lb-close").onclick = close;
      box2.querySelector(".lb-prev").onclick = () => step(-1);
      box2.querySelector(".lb-next").onclick = () => step(1);
      show();
      box2.close = close;
    }
    box._closeLightbox = () => box2 && box2.close();
  }).catch((e) => {
    if (alive) box.innerHTML = `<p class="error">${e.message}</p>`;
  });

  return () => {
    alive = false;
    if (box._closeLightbox) box._closeLightbox();
    for (const u of urls.values()) URL.revokeObjectURL(u);
    urls.clear();
    box.innerHTML = "";
  };
}
