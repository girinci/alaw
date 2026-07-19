// Thin API client. All endpoints are relative (/api/...) — Vite proxies
// them to the FastAPI backend in development.

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    let detail = `İstek başarısız (${response.status})`;
    try {
      const body = await response.json();
      if (body.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* keep default detail */
    }
    throw new ApiError(detail, response.status);
  }
  if (response.status === 204) return null;
  return response.json();
}

export const api = {
  health: () => request("/api/health"),

  // cases
  createCase: (payload) => request("/api/cases", { method: "POST", body: JSON.stringify(payload) }),
  listCases: () => request("/api/cases"),
  getCase: (id) => request(`/api/cases/${id}`),
  deleteCase: (id) => request(`/api/cases/${id}`, { method: "DELETE" }),

  // documents (multipart — no JSON content type)
  uploadDocuments: async (caseId, files, types) => {
    const form = new FormData();
    files.forEach((file) => form.append("files", file));
    form.append("document_types", JSON.stringify(types));
    const response = await fetch(`/api/cases/${caseId}/documents`, { method: "POST", body: form });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new ApiError(body.detail || "Yükleme başarısız.", response.status);
    }
    return response.json();
  },

  // summary
  getSummary: (caseId) => request(`/api/cases/${caseId}/summary`),
  updateSummary: (caseId, payload) =>
    request(`/api/cases/${caseId}/summary`, { method: "PUT", body: JSON.stringify(payload) }),

  // package & draft
  getPackage: (caseId) => request(`/api/cases/${caseId}/package`),
  generateDraft: (caseId, draftType) =>
    request(`/api/cases/${caseId}/draft`, {
      method: "POST",
      body: JSON.stringify({ draft_type: draftType }),
    }),

  // passages & mevzuat (citation UI)
  getPassage: (id) => request(`/api/passages/${id}`),
  getArticle: (kanun, maddeNo) =>
    request(`/api/mevzuat/article?kanun=${encodeURIComponent(kanun)}&madde_no=${encodeURIComponent(maddeNo)}`),

  // rehearsal
  endRehearsal: (sessionId) => request(`/api/rehearsal/${sessionId}/end`, { method: "POST" }),
  getRehearsalReport: (sessionId) => request(`/api/rehearsal/${sessionId}/report`),
  getRehearsalSession: (sessionId) => request(`/api/rehearsal/${sessionId}`),
  listRehearsals: (caseId) => request(`/api/cases/${caseId}/rehearsals`),
};

/**
 * Consume a Server-Sent Events stream from a POST endpoint via fetch.
 * (EventSource only supports GET, so we parse the stream manually.)
 *
 * handlers: { [eventName]: (parsedData) => void }
 * Returns when the stream closes; throws on network failure.
 */
export async function streamSSE(url, options = {}, handlers = {}) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    ...options,
  });
  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => ({}));
    throw new ApiError(body.detail || "Bağlantı kurulamadı.", response.status);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  const dispatch = (rawEvent) => {
    let eventName = "message";
    const dataLines = [];
    for (const line of rawEvent.split("\n")) {
      if (line.startsWith("event:")) eventName = line.slice(6).trim();
      else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
    }
    if (!dataLines.length) return;
    const raw = dataLines.join("\n");
    let data = raw;
    try {
      data = JSON.parse(raw);
    } catch {
      /* keep raw string (e.g. sse-starlette ping) */
    }
    handlers[eventName]?.(data);
  };

  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    // Normalize CRLF (sse-starlette emits \r\n) so event separators match.
    buffer = (buffer + decoder.decode(value, { stream: true })).replace(/\r\n/g, "\n");
    let separator;
    while ((separator = buffer.indexOf("\n\n")) !== -1) {
      const rawEvent = buffer.slice(0, separator);
      buffer = buffer.slice(separator + 2);
      if (rawEvent.trim()) dispatch(rawEvent);
    }
  }
}
