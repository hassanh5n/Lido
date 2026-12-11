import type { ChatResponse, IngestResponse } from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  retryAfterSeconds?: number;
  windowSeconds?: number;

  constructor(
    message: string,
    status: number,
    retryAfterSeconds?: number,
    windowSeconds?: number,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.retryAfterSeconds = retryAfterSeconds;
    this.windowSeconds = windowSeconds;
  }
}

async function parseError(res: Response): Promise<ApiError> {
  let message = "";
  let retryAfterSeconds: number | undefined;
  let windowSeconds: number | undefined;

  try {
    const body = (await res.json()) as {
      detail?: unknown;
      error?: unknown;
      retry_after_seconds?: unknown;
      window_seconds?: unknown;
    };
    if (typeof body.detail === "string" && body.detail.trim()) {
      message = body.detail;
    } else if (typeof body.error === "string" && body.error.trim()) {
      message = body.error;
    }
    if (typeof body.retry_after_seconds === "number" && body.retry_after_seconds > 0) {
      retryAfterSeconds = Math.ceil(body.retry_after_seconds);
    }
    if (typeof body.window_seconds === "number" && body.window_seconds > 0) {
      windowSeconds = Math.ceil(body.window_seconds);
    }
  } catch {
    // Non-JSON error body; fall back to HTTP status text.
  }

  if (retryAfterSeconds === undefined) {
    const headerVal = res.headers.get("Retry-After");
    if (headerVal) {
      const parsed = Number(headerVal);
      if (Number.isFinite(parsed) && parsed > 0) {
        retryAfterSeconds = Math.ceil(parsed);
      }
    }
  }

  if (!message) {
    if (res.status === 429) {
      message = "You have reached the demo limit. Please wait a moment and try again.";
    } else if (res.status === 404) {
      message = "This demo session has expired. Launch the site again to continue.";
    } else if (res.status >= 500) {
      message = "Our server hit a temporary snag. Please try again in a few seconds.";
    } else {
      message = res.statusText || `Request could not be completed (${res.status}).`;
    }
  }

  return new ApiError(message, res.status, retryAfterSeconds, windowSeconds);
}

async function safeFetch(input: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(input, init);
  } catch {
    throw new ApiError(
      "Could not reach the demo server right now. Please check your connection or try again in a few seconds.",
      0,
    );
  }
}

export async function ingestUrl(url: string): Promise<IngestResponse> {
  const res = await safeFetch(`${API_BASE}/api/ingest`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });

  if (!res.ok) {
    throw await parseError(res);
  }

  return (await res.json()) as IngestResponse;
}

export async function sendChat(
  sessionId: string,
  message: string,
  action?: Record<string, unknown>,
): Promise<ChatResponse> {
  const res = await safeFetch(`${API_BASE}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      message,
      ...(action ? { action } : {}),
    }),
  });

  if (!res.ok) {
    throw await parseError(res);
  }

  return (await res.json()) as ChatResponse;
}
