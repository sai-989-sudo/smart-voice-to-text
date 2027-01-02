async function send(url, options, service) {
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new Error(`The ${service} service is not running.`);
  }
  if (response.status === 204) return null;
  const body = await response.json().catch(() => null);
  if (!response.ok || body === null) {
    throw new Error(body?.error || `The ${service} service is not responding.`);
  }
  return body;
}

export function transcribe(blob) {
  const form = new FormData();
  form.append("audio", blob, "recording");
  return send("/speech/transcribe", { method: "POST", body: form }, "speech");
}

export function listen(blob) {
  const form = new FormData();
  form.append("audio", blob, "recording");
  return send("/speech/listen", { method: "POST", body: form }, "speech");
}

const json = (method, data) => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(data),
});

export const checkMedicines = (medications) =>
  send("/speech/check", json("POST", { medications: medications.map(({ photos, ...medicine }) => medicine) }), "speech").then((body) => body.checks);
export const medicineFacts = (name, dose) =>
  send(`/speech/facts?${new URLSearchParams({ name, dose: dose ?? "" })}`, undefined, "speech");
export const listPatients = () => send("/api/patients", undefined, "database");
export const savePatient = (record) => send("/api/patients", json("POST", record), "database");
export const deletePatient = (id) => send(`/api/patients/${id}`, { method: "DELETE" }, "database");
