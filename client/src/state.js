// The only state kept in memory: what was chosen on the start screen. Jobs live in the URL, not here.
//   file      the zip as chosen
//   excluded  names of images the user switched off in the preview (empty = send everything)
//   sendFile  the zip that is actually inspected and uploaded: a copy without the excluded frames, or null
//   dropMissing  how many frames without an image the user chose to leave out of the metadata (0 = none)
export const pending = { kind: "s2", file: null, excluded: new Set(), dropMissing: 0, sendFile: null };
