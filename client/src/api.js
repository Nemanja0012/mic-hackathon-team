// Every call to the server. Paths are relative, so this works behind the Vite proxy and when the server serves the client.

async function request(path, options) {
  let res;
  try {
    res = await fetch(path, options);
  } catch {
    throw new Error("Cannot reach the server. Is it running on port 8000?");
  }
  if (!res.ok) {
    let message = `server answered ${res.status}`;
    try {
      message = (await res.json()).error || message;
    } catch {}
    throw new Error(message);
  }
  return res.json();
}

export const health = () => request("/api/health");
export const listExamples = () => request("/api/examples");
export const runExample = (name) => request(`/api/examples/${encodeURIComponent(name)}/run`, { method: "POST" });
export const getParams = (kind) => request(`/api/params/${kind}`);
export const getJob = (id) => request(`/api/jobs/${id}`);
export const fileUrl = (id, name) => `/api/jobs/${id}/files/${name}`;

export function createJob(kind, file, params, detector) {
  const form = new FormData();
  form.append("kind", kind);
  form.append("file", file);
  form.append("params", JSON.stringify(params));
  form.append("detector", detector);
  return request("/api/jobs", { method: "POST", body: form });
}
