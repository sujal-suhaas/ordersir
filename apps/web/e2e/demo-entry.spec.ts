import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";

const live = process.env.ORDERSIR_E2E_MODE === "live";
const destinations = { Waiter: "Tables", Kitchen: "Kitchen", Admin: "Admin" } as const;
type Role = keyof typeof destinations;

function fixture(name: string) {
  return JSON.parse(readFileSync(resolve("../../contracts/fixtures", name + ".json"), "utf8"));
}

async function installFixtures(page: Page, demo = true) {
  let principal: string | undefined;
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.slice("/api/v1".length);
    const login = () => {
      const session = fixture("waiter-login");
      session.principal.role = principal;
      return route.fulfill({ json: session });
    };
    if (path === "/config") {
      return route.fulfill({ json: { ...fixture("keyless-config"), demo_mode: demo } });
    }
    if (path === "/auth/demo-login" && demo) {
      const { role } = request.postDataJSON();
      principal = role === "admin" ? "owner" : role;
      return login();
    }
    if (path === "/auth/login") {
      const credentials = request.postDataJSON();
      if (credentials.identifier === "waiter" && credentials.pin === "1616") {
        principal = "waiter";
        return login();
      }
    }
    if (path === "/auth/logout") {
      principal = undefined;
      return route.fulfill({ status: 204 });
    }
    if (path === "/auth/refresh" && principal) return login();
    if (principal && request.headers().authorization === "Bearer fixture-only-no-authentication-value") {
      const examples: Record<string, string> = {
        "/tables": "tables", "/menu/items": "menu", "/kitchen/orders": "kitchen-empty",
      };
      if (examples[path]) return route.fulfill({ json: fixture(examples[path]) });
    }
    return route.fulfill({
      status: 401,
      json: { code: "unauthorized", message: "Sign in to continue.", field_errors: {} },
    });
  });
}

for (const role of Object.keys(destinations) as Role[]) {
  test(`${role} enters its workspace, restores the role and signs out`, async ({ page }) => {
    if (!live) await installFixtures(page);
    await page.goto("/");
    await expect(page.getByTestId("app-root")).toBeVisible();
    const entry = page.getByRole("button", { name: role, exact: true });
    await entry.focus();
    await expect(entry).toBeFocused();
    await entry.press("Enter");
    const heading = page.getByRole("heading", { name: destinations[role], level: 1 });
    await expect(heading).toBeVisible();
    const path = "/" + role.toLowerCase();
    await expect(page).toHaveURL(new RegExp(path + "$"));
    if (role === "Waiter") {
      const table = page.getByRole("button", { name: /Table 16, available/i });
      await table.click();
      await expect(table).toHaveAttribute("aria-pressed", "true");
    } else if (role === "Kitchen") {
      await expect(page.getByText("No new tickets", { exact: true })).toBeVisible();
    } else {
      await expect(page.getByRole("heading", { name: "Menu", exact: true })).toBeVisible();
      await expect(page.getByText("Chicken Lollipop", { exact: true }).first()).toBeVisible();
      await expect(page.getByRole("heading", { name: "Tables", exact: true })).toBeVisible();
    }
    await page.goto(role === "Waiter" ? "/admin" : "/waiter");
    await expect(page).toHaveURL(new RegExp(path + "$"));
    await expect(heading).toBeVisible();
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page.getByRole("heading", { name: "OrderSir", level: 1 })).toBeVisible();
    await page.goto(path);
    await expect(page.getByRole("button", { name: role, exact: true })).toBeVisible();
  });
}

test("shared-device staff can enter with their PIN", async ({ page }) => {
  if (!live) await installFixtures(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Staff sign-in" }).click();
  await page.getByLabel("Staff ID", { exact: true }).fill("waiter");
  await page.getByRole("radio", { name: "Use PIN" }).check();
  await page.getByLabel("PIN", { exact: true }).fill("1616");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Tables", level: 1 })).toBeVisible();
});

test("disabled demo offers normal staff sign-in on a narrow screen", async ({ page }) => {
  test.skip(live, "The live smoke runs the unmodified default Compose configuration.");
  await page.setViewportSize({ width: 360, height: 800 });
  await installFixtures(page, false);
  await page.goto("/");
  await expect(page.getByLabel("Staff ID", { exact: true })).toBeVisible();
  for (const role of Object.keys(destinations)) {
    await expect(page.getByRole("button", { name: role, exact: true })).toHaveCount(0);
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
});
