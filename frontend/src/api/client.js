// Base URL of our FastAPI backend. During development this is fixed;
// in a real deployment you'd read this from an environment variable.
const API_BASE = "http://127.0.0.1:8000";

/**
 * Small helper so every function below doesn't repeat the same
 * fetch + error-handling boilerplate.
 */
async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });

  if (!response.ok) {
    throw new Error(`API error ${response.status}: ${response.statusText}`);
  }

  return response.json();
}

// ---------------------------------------------------------------------
// STATUS
// ---------------------------------------------------------------------

export function getStatus() {
  return request("/status");
}

// ---------------------------------------------------------------------
// TASKS
// ---------------------------------------------------------------------

export function createTask(prompt, priority = "normal", imageData = null, imageMediaType = null) {
  const payload = { prompt, priority };
  if (imageData && imageMediaType) {
    payload.image_data = imageData;
    payload.image_media_type = imageMediaType;
  }
  return request("/tasks", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listTasks(status = null) {
  const query = status ? `?status=${status}` : "";
  return request(`/tasks${query}`);
}

export function getTask(taskId) {
  return request(`/tasks/${taskId}`);
}

// ---------------------------------------------------------------------
// SYNC
// ---------------------------------------------------------------------

export function forceSync() {
  return request("/sync", { method: "POST" });
}

// ---------------------------------------------------------------------
// DOCUMENT PARSING
// ---------------------------------------------------------------------

export async function parseDocument(file) {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE}/parse-document`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || `Upload error ${response.status}`);
  }

  return response.json();
}

// ---------------------------------------------------------------------
// DEMO MODE
// ---------------------------------------------------------------------

export function setNetworkOverride(state) {
  return request("/demo/network-override", {
    method: "POST",
    body: JSON.stringify({ state }),
  });
}