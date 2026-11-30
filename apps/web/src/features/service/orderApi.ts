import { api } from "../../shared/api";
import type { components } from "../../shared/api.generated";
import { staffRequest } from "../entry/session";

export type Models = components["schemas"];
export const startTable = (id: string, count: number) =>
  staffRequest((headers) =>
    api.POST("/tables/{table_id}/sessions", {
      headers,
      params: { path: { table_id: id } },
      body: { guest_count: count },
    }),
  );
export const getSession = (id: string, signal?: AbortSignal) =>
  staffRequest((headers) =>
    api.GET("/sessions/{session_id}", {
      headers,
      signal,
      params: { path: { session_id: id } },
    }),
  );
export const createDraft = (id: string, body: Models["CreateDraft"]) =>
  staffRequest((headers) =>
    api.POST("/sessions/{session_id}/drafts", {
      headers,
      params: { path: { session_id: id } },
      body,
    }),
  );
export const getDraft = (id: string, signal?: AbortSignal) =>
  staffRequest((headers) =>
    api.GET("/drafts/{id}", { headers, signal, params: { path: { id } } }),
  );
export const editDraft = (id: string, body: Models["EditDraft"]) =>
  staffRequest((headers) =>
    api.PATCH("/drafts/{id}", { headers, params: { path: { id } }, body }),
  );
export const confirmDraft = (id: string, revision: number) =>
  staffRequest((headers) =>
    api.POST("/drafts/{id}/confirm", {
      headers,
      params: {
        path: { id },
        header: { "Idempotency-Key": "confirm-" + id + "-" + revision },
      },
      body: { revision, acknowledge_preparing_change: false },
    }),
  );
export const getEvents = (after: number, signal: AbortSignal) =>
  staffRequest((headers) =>
    api.GET("/events", {
      headers,
      signal,
      params: { query: { after_seq: after } },
    }),
  );
export const failure = (error: unknown) =>
  error instanceof TypeError
    ? "Connection interrupted. Check your connection and try again."
    : error instanceof Error
      ? error.message
      : "The request failed. Try again.";
