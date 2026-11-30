import { useSyncExternalStore } from "react";
import { QueryClient } from "@tanstack/react-query";
import { api } from "../../shared/api";
import type { components } from "../../shared/api.generated";

type Schema = components["schemas"];
type AuthSession = Schema["AuthSession"];

export const queries = new QueryClient({
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
});

let current: AuthSession | null = null;
let renewing: Promise<AuthSession | null> | undefined;
let generation = 0;
const observers = new Set<() => void>();

function publish(session: AuthSession | null) {
  if (
    session?.principal.id !== current?.principal.id ||
    session?.principal.restaurant_id !== current?.principal.restaurant_id ||
    session?.principal.role !== current?.principal.role
  ) {
    queries.removeQueries({ queryKey: ["staff"] });
  }
  current = session;
  observers.forEach((notify) => notify());
}

function subscribe(notify: () => void) {
  observers.add(notify);
  return () => {
    observers.delete(notify);
  };
}

export function useSession() {
  return useSyncExternalStore(subscribe, () => current);
}

export function destination(role: Schema["Principal"]["role"]) {
  return role === "waiter" || role === "kitchen" ? "/" + role : "/admin";
}

function refresh() {
  if (renewing) return renewing;
  const attempt = generation;
  renewing = api
    .POST("/auth/refresh")
    .then(({ data, response }) => {
      if (attempt !== generation) return current;
      if (!data && response.status !== 401 && response.status !== 403) {
        throw new Error("Could not check your session. Please try again.");
      }
      publish(data ?? null);
      return current;
    })
    .finally(() => {
      renewing = undefined;
    });
  return renewing;
}

export const restoreSession = refresh;

export async function signIn(input: Schema["DemoLogin"] | Schema["Login"]) {
  await renewing;
  const result =
    "role" in input
      ? await api.POST("/auth/demo-login", { body: input })
      : await api.POST("/auth/login", { body: input });
  if (!result.data)
    throw new Error(
      result.error?.message || "Sign-in failed. Please try again.",
    );
  generation++;
  publish(result.data);
}

export async function signOut() {
  await renewing;
  const { response } = await api.POST("/auth/logout");
  if (!response.ok && response.status !== 401)
    throw new Error("Could not sign out. Try again.");
  generation++;
  publish(null);
}

type StaffPath = "/tables" | "/menu/items" | "/kitchen/orders";

export class StaffRequestError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
    readonly current?: Schema["ConflictError"]["current"],
  ) {
    super(message);
  }
}

type StaffResponse<T> = {
  data?: T;
  error?: {
    message?: string;
    code?: string;
    current?: Schema["ConflictError"]["current"];
  };
  response: Response;
};

export async function staffRequest<T>(
  request: (headers: { Authorization: string }) => Promise<StaffResponse<T>>,
): Promise<T> {
  const original = current;
  if (!original) throw new Error("Sign in to continue.");
  const get = (token: string) => request({ Authorization: "Bearer " + token });
  let result = await get(original.access_token);
  if (
    result.response.status === 401 &&
    current?.principal.id === original.principal.id
  ) {
    const renewed =
      current.access_token === original.access_token
        ? await refresh()
        : current;
    if (
      renewed &&
      renewed.principal.id === original.principal.id &&
      renewed.principal.restaurant_id === original.principal.restaurant_id
    ) {
      result = await get(renewed.access_token);
    }
  }
  if (result.data === undefined)
    throw new StaffRequestError(
      result.error?.message || "Request failed. Try again.",
      result.response.status,
      result.error?.code,
      result.error?.current,
    );
  return result.data;
}

export async function readStaff<P extends StaffPath>(
  path: P,
  signal: AbortSignal,
) {
  const data = await staffRequest((headers) =>
    api.GET(path as StaffPath, { signal, headers }),
  );
  type ReadResult = {
    "/tables": Schema["TableList"];
    "/menu/items": Schema["MenuList"];
    "/kitchen/orders": Schema["KitchenQueue"];
  };
  return data as ReadResult[P];
}
