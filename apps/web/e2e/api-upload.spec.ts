import { expect, test } from "@playwright/test";
import { api } from "../src/shared/api";

for (const namedFile of [false, true]) {
  test(`send a recorded ${namedFile ? "File" : "Blob"} as multipart audio`, async () => {
    const bytes = new Uint8Array([0x1a, 0x45, 0xdf, 0xa3]);
    const options = { type: "audio/webm" };
    const file = namedFile
      ? new File([bytes], "table-16.webm", options)
      : new Blob([bytes], options);
    const id = "00000000-0000-4000-8000-000000000004";
    const result = await api.POST("/sessions/{id}/recordings", {
      baseUrl: "http://localhost/api/v1",
      params: { path: { id }, header: { "Idempotency-Key": "capture-1" } },
      body: { file },
      fetch: async (request) => {
        expect(request.url).toBe(`http://localhost/api/v1/sessions/${id}/recordings`);
        expect(request.headers.get("Idempotency-Key")).toBe("capture-1");
        expect(request.headers.get("Content-Type")).toMatch(/^multipart\/form-data; boundary=/);
        const part = (await request.formData()).get("file");
        if (!(part instanceof File)) throw new Error("Expected an uploaded file part");
        expect(part.type).toBe("audio/webm");
        if (namedFile) expect(part.name).toBe("table-16.webm");
        expect(new Uint8Array(await part.arrayBuffer())).toEqual(bytes);
        return Response.json({}, { status: 202 });
      },
    });
    expect(result.response.status).toBe(202);
  });
}
