import { expect, test, type Page } from "@playwright/test";
import { createFirstTicketFixtures } from "./first-ticket-fixtures";

const live = process.env.ORDERSIR_E2E_MODE === "live";
test("waiter and kitchen review, acknowledge, reconnect and close a changed ticket", async ({
  browser,
  baseURL,
}, info) => {
  test.setTimeout(90000);
  const waiterContext = await browser.newContext({
    baseURL,
    viewport: { width: 390, height: 844 },
    reducedMotion: "reduce",
  });
  const kitchenContext = await browser.newContext({
    baseURL,
    viewport: { width: 1280, height: 800 },
    reducedMotion: "reduce",
  });
  const waiter = await waiterContext.newPage(),
    kitchen = await kitchenContext.newPage();
  const fixtures = createFirstTicketFixtures();
  async function enter(page: Page, role: string) {
    if (!live) await fixtures.install(page);
    await page.goto("/");
    await page.getByRole("button", { name: role, exact: true }).click();
  }
  async function capture(page: Page, name: string) {
    const filename = info.outputPath(name + ".png");
    await page.screenshot({ path: filename, fullPage: true });
    await info.attach(name, { path: filename, contentType: "image/png" });
  }
  try {
    await enter(waiter, "Waiter");
    await enter(kitchen, "Kitchen");
    const available = waiter
      .getByRole("button", { name: /^Table .+, available$/i })
      .first();
    const table = (await available.getAttribute("aria-label"))!.split(",")[0];
    await available.click();
    await waiter.getByLabel("Guest count").fill("3");
    await waiter.getByRole("button", { name: "Start session" }).click();
    await waiter.getByRole("button", { name: "Use sample transcript" }).click();
    await waiter.getByRole("button", { name: "Review draft" }).click();
    await waiter.getByRole("button", { name: "Confirm and send" }).click();
    const ticket = kitchen.getByRole("article").filter({
      has: kitchen.getByRole("heading", { name: table, exact: true }),
    });
    const details = ticket.getByRole("button", { name: "View ticket" });
    await details.focus();
    await details.press("Enter");
    const dialog = kitchen.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await expect(
      dialog.getByRole("button", { name: "Close ticket" }),
    ).toBeFocused();
    await expect(dialog).toHaveCSS("animation-name", "none");
    await kitchen.keyboard.press("Escape");
    await expect(details).toBeFocused();
    await ticket.getByRole("button", { name: "Start preparing" }).click();
    await expect(
      waiter.getByRole("article").filter({ hasText: "Chicken Lollipop" }),
    ).toContainText("preparing");
    await waiter
      .getByRole("button", { name: "End session", exact: true })
      .click();
    await expect(
      waiter.getByRole("alert").filter({ hasText: /preparing/i }),
    ).toBeVisible();
    await waiter.getByRole("button", { name: "Another order" }).click();
    await waiter.getByRole("button", { name: "Type order" }).click();
    await waiter
      .getByLabel("Transcript", { exact: true })
      .fill("change the chicken biryani to paneer biryani");
    await waiter.getByRole("button", { name: "Review draft" }).click();
    await waiter.getByRole("button", { name: "Confirm and send" }).click();
    const warning = waiter.getByRole("checkbox", {
      name: /acknowledge.*preparing/i,
    });
    await expect(warning).toBeVisible();
    await capture(waiter, "preparing-warning");
    await warning.check();
    // Exercise a real reconnect in both modes by retiring the current WebSocket.
    await kitchen.evaluate(() => window.dispatchEvent(new Event("offline")));
    await expect(kitchen.getByText(/Live updates disconnected/)).toBeVisible();
    await waiter.getByRole("button", { name: "Confirm and send" }).click();
    await expect(
      waiter.getByRole("heading", { name: "Sent to kitchen" }),
    ).toBeVisible();
    await kitchen.evaluate(() => window.dispatchEvent(new Event("online")));
    await expect(
      ticket.getByText("Order changed", { exact: true }),
    ).toBeVisible();
    await kitchen.reload();
    await expect(
      ticket.getByText("Order changed", { exact: true }),
    ).toBeVisible();
    await details.click();
    await expect(dialog).toContainText("Chicken Biryani");
    await expect(dialog).toContainText("Paneer Biryani");
    await capture(kitchen, "changed-ticket");
    await kitchen.setViewportSize({ width: 390, height: 844 });
    await expect(dialog).toBeVisible();
    expect(
      await kitchen.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(390);
    await capture(kitchen, "changed-ticket-mobile");
    await kitchen.setViewportSize({ width: 1280, height: 800 });
    await dialog.getByRole("button", { name: "Acknowledge change" }).click();
    await expect(
      dialog.getByText("Order changed", { exact: true }),
    ).toHaveCount(0);
    await kitchen.keyboard.press("Escape");
    await ticket.getByRole("button", { name: "Mark ready" }).click();
    await ticket.getByRole("button", { name: "Mark served" }).click();
    await expect(
      waiter.getByRole("article").filter({ hasText: "Paneer Biryani" }),
    ).toContainText("served");
    await waiter
      .getByRole("button", { name: "End session", exact: true })
      .click();
    await expect(
      waiter.getByRole("heading", { level: 1, name: "Tables" }),
    ).toBeVisible();
    await expect(
      waiter.getByRole("button", { name: table + ", available", exact: true }),
    ).toBeVisible();
  } finally {
    await Promise.all([waiterContext.close(), kitchenContext.close()]);
  }
});
