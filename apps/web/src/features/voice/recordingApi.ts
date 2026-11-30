import { api } from "../../shared/api";
import { staffRequest } from "../entry/session";

export const upload = (id: string, key: string, file: Blob) =>
  staffRequest(headers => api.POST("/sessions/{id}/recordings", {
    headers, params: { path: { id }, header: { "Idempotency-Key": key } }, body: { file },
  }));

export const getRecording = (id: string, signal?: AbortSignal) =>
  staffRequest(headers => api.GET("/recordings/{id}", { headers, params: { path: { id } }, signal }));

export const saveTranscript = (id: string, text: string, version: number) =>
  staffRequest(headers => api.POST("/recordings/{id}/transcript", {
    headers, params: { path: { id } }, body: { text, expected_version: version },
  }));

export const reprocess = (id: string) =>
  staffRequest(headers => api.POST("/recordings/{id}/reprocess", { headers, params: { path: { id } } }));

export const getAudio = (id: string) =>
  staffRequest(headers => api.GET("/recordings/{id}/audio", {
    headers, params: { path: { id } }, parseAs: "blob",
  }));
