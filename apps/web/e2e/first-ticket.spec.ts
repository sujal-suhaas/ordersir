import { expect, test, type Browser, type BrowserContext, type Page } from "@playwright/test";
import { createFirstTicketFixtures } from "./first-ticket-fixtures";

test.describe("first confirmed order", () => {
  const live = process.env.ORDERSIR_E2E_MODE === "live";

  async function enter(browser: Browser, baseURL: string, role: string, fixtures = createFirstTicketFixtures()) {
    const context = await browser.newContext({ baseURL });
    const page = await context.newPage();
    const controls = live ? undefined : await fixtures.install(page);
    await page.goto("/");
    await page.getByRole("button", { name: role, exact: true }).click();
    return { context, page, controls };
  }

  async function startTable(waiter: Page) {
    await expect(waiter.getByRole("heading", { level: 1, name: "Tables" })).toBeVisible();
    const table = waiter.getByRole("button", { name: /^Table .+, available$/i }).first();
    const label = (await table.getAttribute("aria-label"))!.split(",")[0];
    await table.click();
    await waiter.getByLabel("Guest count").fill("3");
    await waiter.getByRole("button", { name: "Start session" }).click();
    return label;
  }

  test("the reviewed order appears once after a lost confirmation response", async ({ browser, baseURL }) => {
    const fixtures = createFirstTicketFixtures();
    const waiter = await enter(browser, baseURL!, "Waiter", fixtures);
    let kitchenContext: BrowserContext | undefined;
    try {
      const kitchen = await enter(browser, baseURL!, "Kitchen", fixtures);
      kitchenContext = kitchen.context;
      await expect(kitchen.page.getByRole("heading", { level: 1, name: "Kitchen" })).toBeVisible();
      await expect(kitchen.page.getByText("Live updates connected", { exact: true })).toBeVisible();
      const table = await startTable(waiter.page);
      await waiter.page.getByRole("button", { name: "Use sample transcript" }).click();
      await expect(waiter.page.getByLabel("Transcript", { exact: true })).toHaveValue(/two chicken lollipops/i);
      await waiter.page.getByRole("button", { name: "Review draft" }).click();
      await expect(waiter.page.getByRole("heading", { name: "Review order" })).toBeVisible();
      await expect(waiter.page.getByLabel("Quantity for Chicken Lollipop")).toHaveValue("2");
      await waiter.page.getByLabel("Instructions for Chicken Lollipop").fill("Sauce on the side");
      // The seeded table has no previously submitted tickets. A draft cannot appear here.
      const ticket = kitchen.page.locator("article").filter({
        has: kitchen.page.getByRole("heading", { name: table, exact: true }),
      }).filter({ hasText: "Chicken Lollipop" });
      await expect(ticket).toHaveCount(0);
      const keys: string[] = [];
      waiter.controls?.loseNextConfirmationResponse();
      await waiter.page.route("**/api/v1/drafts/*/confirm", async (route) => {
        keys.push(route.request().headers()["idempotency-key"]);
        if (!live) return route.fallback();
        if (keys.length === 1) {
          const committed = await route.fetch();
          expect(committed.ok()).toBeTruthy();
          await route.abort("connectionreset");
        } else {
          await route.continue();
        }
      });
      const send = waiter.page.getByRole("button", { name: "Confirm and send" });
      await send.click();
      await expect(ticket).toHaveCount(1);
      await send.click();
      await expect(waiter.page.getByRole("heading", { name: "Sent to kitchen" })).toBeVisible();
      expect(keys).toHaveLength(2);
      expect(keys[0]).toBeTruthy();
      expect(keys[1]).toBe(keys[0]);
      const lollipop = ticket.getByRole("listitem").filter({ hasText: "Chicken Lollipop" });
      await expect(lollipop).toContainText(/2\s*×\s*Chicken Lollipop/);
      await expect(lollipop).toContainText("Sauce on the side");
      await expect(ticket.getByRole("listitem").filter({ hasText: "Chicken Biryani" }))
        .toContainText(/1\s*×\s*Chicken Biryani/);
      await expect(ticket).toHaveCount(1);
    } finally {
      await kitchenContext?.close();
      await waiter.context.close();
    }
  });

  test("an ambiguous dish requires an explicit waiter decision", async ({ browser, baseURL }) => {
    const waiter = await enter(browser, baseURL!, "Waiter");
    try {
      await startTable(waiter.page);
      await waiter.page.getByRole("button", { name: "Type order" }).click();
      await waiter.page.getByLabel("Transcript", { exact: true }).fill("one biryani");
      await waiter.page.getByRole("button", { name: "Review draft" }).click();
      const send = waiter.page.getByRole("button", { name: "Confirm and send" });
      await expect(send).toBeDisabled();
      await waiter.page.getByRole("button", { name: "Use Paneer Biryani" }).click();
      await expect(send).toBeEnabled();
    } finally {
      await waiter.context.close();
    }
  });

  test("manual menu entry produces an editable structured draft", async ({ browser, baseURL }) => {
    const waiter = await enter(browser, baseURL!, "Waiter");
    try {
      await startTable(waiter.page);
      await waiter.page.getByRole("button", { name: "Add menu items" }).click();
      await waiter.page.getByRole("searchbox", { name: "Search menu" }).fill("Chicken Lollipop");
      await waiter.page.getByRole("button", { name: "Add Chicken Lollipop", exact: true }).click();
      await waiter.page.getByRole("button", { name: "Review draft" }).click();
      await expect(waiter.page.getByRole("heading", { name: "Review order" })).toBeVisible();
      await expect(waiter.page.getByLabel("Quantity for Chicken Lollipop")).toHaveValue("1");
      await expect(waiter.page.getByRole("button", { name: "Confirm and send" })).toBeEnabled();
    } finally {
      await waiter.context.close();
    }
  });
});
