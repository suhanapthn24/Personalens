/**
 * Thin typed fetch client for the PersonaLens backend.
 * All calls go through NEXT_PUBLIC_API_BASE_URL, set in .env -- the
 * frontend never holds an LLM/database credential; the backend is the
 * only thing that talks to Postgres/Neo4j/the LLM provider.
 */
import type {
  ConceptState,
  ConceptSummary,
  GraphNeighbourhood,
  Probe,
  ProbeSubmitResult,
  Recommendation,
} from "@/types";

const BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

// The backend returns FastAPI-style JSON error bodies ({"detail": "..."}) --
// surface that message directly rather than dumping the raw response body
// (which would otherwise show up verbatim in the chat/probe UI as e.g.
// `API error 503: {"detail":"..."}`).
async function readErrorMessage(res: Response): Promise<string> {
  const text = await res.text();
  try {
    const body = JSON.parse(text);
    if (typeof body.detail === "string") return body.detail;
  } catch {
    // Response body wasn't JSON -- fall through to the raw text below.
  }
  return text || `Request failed with status ${res.status}`;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options?.headers || {}) },
  });
  if (!res.ok) {
    throw new Error(await readErrorMessage(res));
  }
  return res.json() as Promise<T>;
}

export const api = {
  listConcepts: (courseId: string, userId: string) =>
    request<ConceptSummary[]>(`/courses/${courseId}/concepts?user_id=${userId}`),

  getConceptState: (conceptId: string, userId: string) =>
    request<ConceptState>(`/concepts/${conceptId}/state?user_id=${userId}`),

  getConceptGraph: (conceptId: string) =>
    request<GraphNeighbourhood>(`/concepts/${conceptId}/graph`),

  getRecommendations: (courseId: string, userId: string) =>
    request<Recommendation[]>(`/recommendations?course_id=${courseId}&user_id=${userId}`),

  getNextProbe: (courseId: string, userId: string) =>
    request<Probe>(`/probes/next?course_id=${courseId}&user_id=${userId}`),

  submitProbe: (probeId: string, userId: string, response: string) =>
    request<ProbeSubmitResult>(`/probes/${probeId}/submit`, {
      method: "POST",
      body: JSON.stringify({ user_id: userId, response }),
    }),

  uploadDocument: async (courseId: string, userId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(
      `${BASE_URL}/documents/upload?course_id=${courseId}&user_id=${userId}`,
      { method: "POST", body: form }
    );
    if (!res.ok) throw new Error(await readErrorMessage(res));
    return res.json();
  },

  sendChat: (userId: string, message: string) =>
    request<{ response: string; grounded_on: unknown }>(`/chat`, {
      method: "POST",
      body: JSON.stringify({ user_id: userId, message }),
    }),

  submitFeedback: (userId: string, targetType: string, rating: number, comment?: string) =>
    request(`/feedback`, {
      method: "POST",
      body: JSON.stringify({ user_id: userId, target_type: targetType, rating, comment }),
    }),
};
