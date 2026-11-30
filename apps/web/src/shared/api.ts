import createClient, { defaultBodySerializer } from "openapi-fetch";
import type { paths } from "./api.generated";

export const api = createClient<paths>({
  baseUrl: "/api/v1",
  bodySerializer(body: unknown) {
    if (body && typeof body === "object" && "file" in body && body.file instanceof Blob) {
      const form = new FormData();
      form.append("file", body.file);
      return form;
    }
    return defaultBodySerializer(body);
  },
});
