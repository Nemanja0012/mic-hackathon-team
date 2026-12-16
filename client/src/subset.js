// Builds a copy of a zip without the frames the user switched off, so only the chosen frames are inspected and
// uploaded. The metadata file's "frames" list is cut to match (the server checks that the two agree).
import { unzipSync, zipSync } from "three/examples/jsm/libs/fflate.module.js";

const IMAGE = /\.(png|jpe?g|webp|gif|bmp|tiff?)$/i;

export async function buildSubset(file, excluded) {
  const all = unzipSync(new Uint8Array(await file.arrayBuffer()));
  const out = {};
  for (const [name, data] of Object.entries(all)) {
    if (name.endsWith("/")) continue;
    if (excluded.has(name)) continue;
    if (/\.json$/i.test(name) && !/(^|\/)(__MACOSX\/|\.)/.test(name)) {
      out[name] = [cutFrames(name, data, excluded), { level: 6 }];
    } else {
      // Images are already compressed, so store them as they are.
      out[name] = [data, { level: IMAGE.test(name) ? 0 : 6 }];
    }
  }
  const zipped = zipSync(out);
  return new File([zipped], file.name, { type: "application/zip" });
}

// Frame names in meta.json may be relative to the folder that holds meta.json.
function cutFrames(name, data, excluded) {
  let meta;
  try { meta = JSON.parse(new TextDecoder().decode(data).replace(/^﻿/, "")); } catch { return data; }
  if (!meta || !Array.isArray(meta.frames)) return data;
  const dir = name.includes("/") ? name.slice(0, name.lastIndexOf("/") + 1) : "";
  const kept = meta.frames.filter((f) => !(f && typeof f.file === "string" && (excluded.has(f.file) || excluded.has(dir + f.file))));
  if (kept.length === meta.frames.length) return data;
  meta.frames = kept;
  return new TextEncoder().encode(JSON.stringify(meta, null, 2));
}
