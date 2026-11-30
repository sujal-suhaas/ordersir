import { useEffect, useState } from "react";
import { queries, restoreSession, useSession } from "../entry/session";
import { getEvents, type Models } from "./orderApi";

export function useKitchenFeed(sessionId?: string) {
  const session = useSession();
  const token = session?.access_token;
  const restaurant = session?.principal.restaurant_id;
  const [status, setStatus] = useState("Connecting to the kitchen…");
  useEffect(() => {
    if (!token || !restaurant) return;
    let stopped = false;
    let socket: WebSocket | undefined;
    let timer: ReturnType<typeof setTimeout>;
    let failures = 0;
    let connectedOnce = false;
    let lastSeen = 0;
    const controller = new AbortController();
    const key = sessionId
      ? ["staff", "session", sessionId]
      : ["staff", "kitchen"];
    const reload = () => queries.invalidateQueries({ queryKey: key });
    async function recover(connection: WebSocket, after: number) {
      const current = () =>
        !stopped &&
        connection === socket &&
        connection.readyState === WebSocket.OPEN;
      try {
        if (connectedOnce) {
          let cursor = after;
          while (current()) {
            const page = await getEvents(cursor, controller.signal);
            if (!page.has_more || page.next_seq <= cursor) break;
            cursor = page.next_seq;
          }
        }
        if (!current()) return;
        await reload();
        if (!current()) return;
        if (queries.getQueryState(key)?.status === "error")
          throw new Error("Snapshot unavailable");
        lastSeen = Math.max(
          lastSeen,
          sessionId
            ? 0
            : (queries.getQueryData<Models["KitchenQueue"]>(key)?.last_seq ??
                0),
        );
        connectedOnce = true;
        failures = 0;
        setStatus("Live updates connected");
      } catch {
        if (current()) connection.close();
      }
    }
    function connect() {
      if (stopped || offline) return;
      const url = new URL("/ws", window.location.href);
      url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
      const connection = new WebSocket(url);
      socket = connection;
      connection.onopen = () => {
        if (stopped) return;
        const auth: Models["SocketAuth"] = {
          type: "authenticate",
          access_token: token!,
        };
        connection.send(JSON.stringify(auth));
        void recover(connection, lastSeen);
      };
      connection.onmessage = ({ data }) => {
        if (stopped || connection !== socket) return;
        let event: Models["ServiceEvent"];
        try {
          event = JSON.parse(data);
        } catch {
          return;
        }
        if (
          !event ||
          typeof event.type !== "string" ||
          event.restaurant_id !== restaurant ||
          !Number.isSafeInteger(event.seq) ||
          event.seq <= lastSeen
        )
          return;
        lastSeen = event.seq;
        if (
          (!sessionId || event.session_id === sessionId) &&
          (event.type.startsWith("order.") || event.type === "session.ended")
        ) {
          void reload().then(() => {
            if (
              !stopped &&
              connection === socket &&
              queries.getQueryState(key)?.status === "error"
            )
              connection.close();
          });
        }
      };
      connection.onclose = async (event) => {
        if (stopped || connection !== socket) return;
        setStatus("Live updates disconnected · reconnecting");
        if (event.code === 1008) {
          try {
            await restoreSession();
          } catch {
            /* Retry when the connection returns. */
          }
        }
        if (!stopped && !offline)
          timer = setTimeout(
            connect,
            Math.min(1000 * 2 ** Math.min(failures++, 4), 15000),
          );
      };
    }
    let offline = !navigator.onLine;
    const disconnect = () => {
      offline = true;
      clearTimeout(timer);
      socket?.close();
      setStatus("Live updates disconnected · reconnecting");
    };
    const resume = () => {
      if (!offline) return;
      offline = false;
      clearTimeout(timer);
      connect();
    };
    window.addEventListener("offline", disconnect);
    window.addEventListener("online", resume);
    connect();
    return () => {
      stopped = true;
      window.removeEventListener("offline", disconnect);
      window.removeEventListener("online", resume);
      clearTimeout(timer);
      controller.abort();
      socket?.close();
    };
  }, [token, restaurant, sessionId]);
  return status;
}
