import { expect, test, type Page } from "@playwright/test";
import { installVoiceFixtures } from "./voice-capture-fixtures";

const live = process.env.ORDERSIR_E2E_MODE === "live";

test.use({
  viewport: { width: 390, height: 844 },
  launchOptions: { args: ["--use-fake-device-for-media-stream"] },
});

async function openTable(page: Page) {
  await page.goto("/");
  await page.getByRole("button", { name: "Waiter", exact: true }).click();
  await page.getByRole("button", { name: /^Table .+, available$/i }).first().click();
  await page.getByRole("button", { name: "Start session" }).click();
}

test.describe("keyless voice capture", () => {
  test.setTimeout(120_000);

  test("a stopped clip survives a dropped upload reply, plays back and becomes a reviewed order", async ({ context, page }) => {
    await context.grantPermissions(["microphone"]);
    await page.emulateMedia({ reducedMotion: "reduce" });
    const fixture = live ? undefined : await installVoiceFixtures(page);
    await openTable(page);
    const keys: string[] = [];
    fixture?.loseNextResponse();
    await page.route("**/api/v1/sessions/*/recordings", async (route) => {
      keys.push(route.request().headers()["idempotency-key"]);
      if (!live) return route.fallback();
      if (keys.length === 1) {
        expect((await route.fetch()).ok()).toBeTruthy();
        await route.abort("connectionreset");
      } else await route.continue();
    });
    await page.getByRole("button", { name: "Start recording", exact: true }).click();
    const stop = page.getByRole("button", { name: "Stop recording" });
    await expect(stop).toBeVisible();
    await expect(page.getByTestId("capture-meter")).toBeHidden();
    await expect(page.getByLabel("Recording duration")).toHaveText(/0:0[1-9]/);
    await stop.click();
    await expect(page.getByRole("button", { name: "Retry upload" })).toBeVisible();
    await page.reload();
    await expect(page.getByLabel("Recording transcript")).toBeVisible();
    expect(keys.length).toBe(2);
    expect(keys[1]).toBe(keys[0]);
    await page.getByRole("button", { name: "Load playback" }).click();
    const player = page.getByLabel("Recorded order audio");
    await expect(player).toBeVisible();
    await expect.poll(() => player.evaluate(el => (el as HTMLAudioElement).readyState)).toBeGreaterThan(0);
    await page.getByLabel("Recording transcript").fill("two chicken lollipops and one chicken biryani");
    await page.getByRole("button", { name: "Review recorded order" }).click();
    await expect(page.getByRole("heading", { name: "Review order" })).toBeVisible();
    await expect(page.getByLabel("Quantity for Chicken Lollipop")).toHaveValue("2");
    await expect(page.getByRole("button", { name: "Confirm and send" })).toBeEnabled();
    await expect(page.getByRole("button", { name: "Correct recording transcript" })).toBeVisible();
    await page.getByRole("button", { name: "Correct recording transcript" }).click();
    await page.getByLabel("Recording transcript").fill("three chicken lollipops");
    await page.getByRole("button", { name: "Review recorded order" }).click();
    await expect(page.getByLabel("Quantity for Chicken Lollipop")).toHaveValue("3");
    await page.getByRole("button", { name: "Confirm and send" }).click();
    await expect(page.getByRole("heading", { name: "Sent to kitchen" })).toBeVisible();
  });

  test("a denied microphone still lets the waiter confirm a sample", async ({ page }) => {
    if (!live) await installVoiceFixtures(page);
    await page.addInitScript(() => {
      navigator.mediaDevices.getUserMedia = async () => { throw new DOMException("Denied", "NotAllowedError"); };
    });
    await openTable(page);
    await page.getByRole("button", { name: "Start recording" }).click();
    await expect(page.getByRole("alert")).toContainText(/microphone/i);
    await page.getByRole("button", { name: "Use sample transcript" }).click();
    await page.getByRole("button", { name: "Review draft" }).click();
    await page.getByRole("button", { name: "Confirm and send" }).click();
    await expect(page.getByRole("heading", { name: "Sent to kitchen" })).toBeVisible();
  });
});
