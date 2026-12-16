// Builds a copy of a zip without the frames the user switched off, so only the chosen frames are inspected and
// uploaded. The metadata file's "frames" list is cut to match (the server checks that the two agree).
import { unzipSync, zipSync } from "three/examples/jsm/libs/fflate.module.js";
import { matchFrames } from "./framematch.js";

const IMAGE = /\.(png|jpe?g|webp|gif|bmp|tiff?)$/i;

export async function buildSubset(file, excluded) {
  const all = unzipSync(new Uint8Array(await file.arrayBuffer()));
  const out = {};
  const names = Object.keys(all);
  for (const [name, data] of Object.entries(all)) {
    if (name.endsWith("/")) continue;
    if (excluded.has(name)) continue;
    if (/\.json$/i.test(name) && !/(^|\/)(__MACOSX\/|\.)/.test(name)) {
      out[name] = [cutFrames(name, data, excluded, names), { level: 6 }];
    } else {
      // Images are already compressed, so store them as they are.
      out[name] = [data, { level: IMAGE.test(name) ? 0 : 6 }];
    }
  }
  const zipped = zipSync(out);
  return new File([zipped], file.name, { type: "application/zip" });
}

// The metadata may name its frames in many ways (see framematch.js), so the frames to drop are found with the same matching
// the server uses. Frames that cannot be matched to an image stay in the list.
function cutFrames(name, data, excluded, names) {
  let doc;
  try { doc = JSON.parse(new TextDecoder().decode(data).replace(/^\uFEFF/, "")); } catch { return data; }
  const bare = Array.isArray(doc);
  const list = bare ? doc : doc && doc.frames;
  if (!Array.isArray(list) || !list.length) return data;
  const { rows } = matchFrames(list, name, names);
  const kept = list.filter((_, k) => !(rows[k].file && excluded.has(rows[k].file)));
  if (kept.length === list.length) return data;
  return new TextEncoder().encode(JSON.stringify(bare ? kept : { ...doc, frames: kept }, null, 2));
}