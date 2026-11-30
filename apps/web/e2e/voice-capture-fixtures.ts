import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { Page } from "@playwright/test";
import type { components } from "../src/shared/api.generated";
import { createFirstTicketFixtures } from "./first-ticket-fixtures";

type S = components["schemas"];
export async function installVoiceFixtures(page: Page) {
  await createFirstTicketFixtures().install(page);
  const sample = <T>(name: string): T => JSON.parse(readFileSync(resolve("../../contracts/fixtures", name + ".json"), "utf8"));
  const draft = sample<S["Draft"]>("first-draft");
  const recording: S["Recording"] = {
    id: "3486e977-7e0e-4f8e-819c-12e003b32f85", session_id: draft.session_id,
    status: "awaiting_transcript", storage_backend: "local", created_at: new Date().toISOString(),
    transcript: null, draft_id: null, failure_message: null,
  };
  let audio = Buffer.alloc(0);
  let mime = "audio/webm";
  let receipt = "";
  let loseNext = false;
  await page.route("**/api/v1/sessions/*/recordings", async route => {
    const upload = route.request();
    const key = upload.headers()["idempotency-key"];
    if (receipt && receipt !== key) throw new Error("A retried capture changed its upload key.");
    const form = await new Response(new Uint8Array(upload.postDataBuffer()!), { headers: { "Content-Type": upload.headers()["content-type"] } }).formData();
    const file = form.get("file");
    if (!(file instanceof Blob) || file.size === 0) throw new Error("Expected a nonempty browser recording.");
    audio = Buffer.from(await file.arrayBuffer());
    mime = file.type;
    receipt = key;
    if (loseNext) { loseNext = false; await route.abort("connectionreset"); return; }
    await route.fulfill({ status: 202, json: recording });
  });
  await page.route("**/api/v1/recordings/**", async route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/audio")) return route.fulfill({ body: audio, contentType: mime });
    if (path.endsWith("/transcript")) {
      const body = route.request().postDataJSON();
      if (body.expected_version !== (recording.transcript?.version ?? 0)) throw new Error("Incorrect transcript version");
      recording.transcript = { version: body.expected_version + 1, text: body.text, source: "manual", segments: [], language: null };
      if (body.expected_version > 0) draft.id = "96907d19-bbd9-4220-8f70-4a5676f084d0";
      recording.draft_id = draft.id;
      recording.status = "transcribed";
      draft.text = body.text;
      if (body.text === "three chicken lollipops") {
        draft.operations = [{ type: "add_item",
          menu_item_id: sample<S["MenuList"]>("menu").items.find(item => item.name === "Chicken Lollipop")!.id,
          quantity: 3, instructions: "" }];
      }
      draft.recording_id = recording.id;
      draft.source = "voice";
      return route.fulfill({ status: 202, json: recording });
    }
    return route.fulfill({ json: recording });
  });
  await page.route("**/api/v1/drafts/*", route =>
    recording.draft_id && route.request().url().endsWith("/" + draft.id) ? route.fulfill({ json: draft }) : route.fallback());
  await page.route("**/api/v1/drafts/*/confirm", route => {
    if (!recording.draft_id || !route.request().url().endsWith("/" + draft.id + "/confirm")) return route.fallback();
    draft.status = "confirmed";
    return route.fulfill({ json: sample("confirmation") });
  });
  return { loseNextResponse() { loseNext = true; } };
}
