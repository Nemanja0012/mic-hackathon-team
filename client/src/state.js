// The only state kept in memory: what was chosen on the start screen. Jobs live in the URL, not here.
//   file      the zip as chosen
//   excluded  names of images the user switched off in the preview (empty = send everything)
//   sendFile  the zip that is actually inspected and uploaded: a copy without the excluded frames, or null
export const pending = { kind: "s2", file: null, excluded: new Set(), sendFile: null };
