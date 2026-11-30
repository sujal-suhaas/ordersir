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
export const confirmDraft = (
  id: string,
  revision: number,
  acknowledgePreparing = false,
) =>
  staffRequest((headers) =>
    api.POST("/drafts/{id}/confirm", {
      headers,
      params: {
        path: { id },
        header: {
          "Idempotency-Key":
            "confirm-" +
            id +
            "-" +
            revision +
            (acknowledgePreparing ? "-ack" : ""),
        },
      },
      body: { revision, acknowledge_preparing_change: acknowledgePreparing },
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

export const advanceTicket = (
  ticket: Models["Ticket"],
  status: Models["ChangeStatus"]["status"],
) =>
  staffRequest((headers) =>
    api.PATCH("/orders/{id}/status", {
      headers,
      params: { path: { id: ticket.id } },
      body: { status, version: ticket.version },
    }),
  );
export const acknowledgeChange = (id: string, eventId: string) =>
  staffRequest((headers) =>
    api.POST("/orders/{id}/events/{event_id}/ack", {
      headers,
      params: { path: { id, event_id: eventId } },
    }),
  );
export const endSession = (id: string) =>
  staffRequest((headers) =>
    api.POST("/sessions/{id}/end", { headers, params: { path: { id } } }),
  );
