import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { Page, WebSocketRoute } from "@playwright/test";
import type { components } from "../src/shared/api.generated";

type S = components["schemas"];
const fixture = <T>(name: string): T =>
  JSON.parse(
    readFileSync(resolve("../../contracts/fixtures", name + ".json"), "utf8"),
  );

// Each test gets one isolated restaurant shared by its waiter and kitchen contexts.
export function createFirstTicketFixtures() {
  let session: S["TableSession"] | undefined;
  let draft: S["Draft"] | undefined;
  const kitchen = fixture<S["KitchenQueue"]>("kitchen-empty");
  const menu = fixture<S["MenuList"]>("menu");
  const sockets = new Set<WebSocketRoute>();
  const receipts = new Map<
    string,
    { revision: number; draftId: string; result: S["ConfirmedTickets"] }
  >();
  const events: S["ServiceEvent"][] = [];

  async function install(page: Page) {
    let role: S["Principal"]["role"] | undefined;
    let loseNext = false;
    await page.routeWebSocket("**/ws", (socket) => {
      socket.onMessage((frame) => {
        const auth = JSON.parse(String(frame));
        if (
          role !== "kitchen" ||
          auth.type !== "authenticate" ||
          auth.access_token !==
            fixture<S["AuthSession"]>("waiter-login").access_token
        ) {
          socket.close({ code: 1008 });
          return;
        }
        sockets.add(socket);
        socket.onClose(() => {
          sockets.delete(socket);
        });
      });
    });
    await page.route("**/api/v1/**", async (route) => {
      const request = route.request();
      const url = new URL(request.url());
      const path = url.pathname.slice("/api/v1".length);
      const respond = (json: unknown, status = 200) =>
        route.fulfill({ json, status });
      const reject = (status: number, message: string) =>
        respond({ code: "fixture_error", message, field_errors: {} }, status);
      if (path === "/config") return respond(fixture("keyless-config"));
      const login = fixture<S["AuthSession"]>("waiter-login");
      if (path === "/auth/demo-login" || path === "/auth/refresh") {
        if (path === "/auth/demo-login") role = request.postDataJSON().role;
        if (!role) return reject(401, "Sign in to continue.");
        login.principal.role = role;
        login.principal.name = "Demo " + role;
        return respond(login);
      }
      if (
        !role ||
        request.headers().authorization !== "Bearer " + login.access_token
      )
        return reject(401, "Sign in to continue.");
      if (path === "/kitchen/orders")
        return role === "kitchen"
          ? respond(kitchen)
          : reject(403, "Kitchen access required.");
      if (path === "/events") {
        const after = Number(url.searchParams.get("after_seq"));
        return respond({
          events: events.filter((event) => event.seq > after),
          has_more: false,
          next_seq: kitchen.last_seq,
        });
      }
      if (role !== "waiter") return reject(403, "Waiter access required.");
      if (path === "/tables") {
        const tables = fixture<S["TableList"]>("tables");
        tables.tables[0].active_session_id = session?.id ?? null;
        return respond(tables);
      }
      if (path === "/menu/items") return respond(menu);
      if (path.startsWith("/tables/") && path.endsWith("/sessions")) {
        if (session) return reject(409, "Table already occupied.");
        session = fixture<S["TableSession"]>("started-session");
        session.guest_count = request.postDataJSON().guest_count;
        return respond(session, 201);
      }
      if (session && path === "/sessions/" + session.id)
        return respond(session);
      if (session && path === "/sessions/" + session.id + "/drafts") {
        const body = request.postDataJSON() as S["CreateDraft"];
        draft = fixture<S["Draft"]>(
          body.source !== "manual" && body.text === "one biryani"
            ? "ambiguous-draft"
            : "first-draft",
        );
        draft.source = body.source;
        if (body.source === "manual") {
          draft.text = "";
          draft.operations = body.items.map((item) => ({
            ...item,
            type: "add_item",
            instructions: item.instructions ?? "",
          }));
        } else {
          draft.text = body.text;
        }
        return respond(draft, 201);
      }
      if (draft && path === "/drafts/" + draft.id && request.method() === "GET")
        return respond(draft);
      if (
        draft &&
        path === "/drafts/" + draft.id &&
        request.method() === "PATCH"
      ) {
        const edit = request.postDataJSON() as S["EditDraft"];
        if (edit.revision !== draft.revision)
          return reject(409, "Refresh this draft.");
        if ("operations" in edit) {
          draft.operations = edit.operations;
          draft.issues = draft.issues.filter(
            (issue) => !edit.resolved_issue_ids.includes(issue.id),
          );
        } else draft.text = edit.text;
        draft.revision++;
        return respond(draft);
      }
      if (draft && session && path === "/drafts/" + draft.id + "/confirm") {
        const key = request.headers()["idempotency-key"];
        const body = request.postDataJSON() as S["ConfirmDraft"];
        if (!key) return reject(422, "Confirmation needs an idempotency key.");
        const previous = receipts.get(key);
        if (previous)
          return previous.revision === body.revision &&
            previous.draftId === draft.id
            ? respond(previous.result)
            : reject(409, "Key used for another confirmation.");
        if (
          draft.status !== "pending_review" ||
          body.revision !== draft.revision ||
          draft.issues.length ||
          !draft.operations.length
        )
          return reject(409, "Review this draft before sending.");
        const ticket = fixture<S["KitchenQueue"]>("kitchen-first").tickets[0];
        ticket.source = draft.source;
        ticket.items = draft.operations.map((op, i) => {
          if (op.type !== "add_item")
            throw new Error("Unexpected operation in first-ticket fixture");
          const item = menu.items.find((item) => item.id === op.menu_item_id)!;
          return {
            ...ticket.items[0],
            id: ticket.items[i]?.id ?? op.menu_item_id,
            menu_item_id: item.id,
            name: item.name,
            price_paise: item.price_paise,
            quantity: op.quantity,
            instructions: op.instructions,
          };
        });
        draft.status = "confirmed";
        kitchen.tickets.push(ticket);
        session.tickets.push(ticket);
        const event = fixture<S["EventPage"]>("change-events").events[0];
        event.seq = ++kitchen.last_seq;
        event.type = "order.created";
        event.order_id = ticket.id;
        event.version = ticket.version;
        events.push(event);
        for (const socket of sockets) socket.send(JSON.stringify(event));
        const result = fixture<S["ConfirmedTickets"]>("confirmation");
        result.draft_id = draft.id;
        result.tickets = [{ id: ticket.id, version: ticket.version }];
        receipts.set(key, {
          draftId: draft.id,
          revision: body.revision,
          result,
        });
        if (loseNext) {
          loseNext = false;
          return route.abort("connectionreset");
        }
        return respond(result);
      }
      return reject(404, "No fixture for " + path);
    });
    return {
      loseNextConfirmationResponse() {
        loseNext = true;
      },
    };
  }
  return { install };
}
