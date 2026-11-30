import { useEffect, useRef, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  CircleCheck,
  ClipboardList,
  MessageSquare,
  Plus,
  ReceiptText,
  Users,
} from "lucide-react";
import { queries, readStaff, StaffRequestError } from "../entry/session";
import {
  createDraft,
  endSession,
  failure,
  getDraft,
  getSession,
  startTable,
  type Models,
} from "./orderApi";
import { MenuPicker } from "./MenuPicker";
import { useKitchenFeed } from "./kitchenFeed";
import { DraftReview } from "./DraftReview";
import { VoiceCapture } from "../voice/VoiceCapture";

export function TableStart({
  table,
  onOpen,
}: {
  table: Models["RestaurantTable"];
  onOpen: (id: string) => void;
}) {
  const [count, setCount] = useState("2"),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const lock = useRef(false);
  async function start() {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setError("");
    try {
      if (table.active_session_id) {
        onOpen(table.active_session_id);
        return;
      }
      const session = await startTable(table.id, Number(count));
      queries.setQueryData(["staff", "session", session.id], session);
      void queries.invalidateQueries({ queryKey: ["staff", "tables"] });
      onOpen(session.id);
    } catch (reason) {
      setError(failure(reason));
      void queries.invalidateQueries({ queryKey: ["staff", "tables"] });
    } finally {
      setBusy(false);
      lock.current = false;
    }
  }
  return (
    <form
      className="order-card start-card order-pad"
      onSubmit={(e) => {
        e.preventDefault();
        void start();
      }}
    >
      <div className="dish-head">
        <h2>Table {table.label}</h2>
        <span className="count-chip">{table.capacity} seats</span>
      </div>
      {!table.active_session_id && (
        <label>
          Guest count
          <input
            type="number"
            required
            min={1}
            step={1}
            inputMode="numeric"
            value={count}
            onChange={(e) => setCount(e.target.value)}
          />
        </label>
      )}
      {error && (
        <p role="alert" className="inline-error">
          {error}
        </p>
      )}
      <button className="primary" disabled={busy}>
        {table.active_session_id ? "Open session" : "Start session"}{" "}
        <ArrowRight size={18} />
      </button>
    </form>
  );
}

function OrderTicket({
  ticket,
  children,
}: {
  ticket: Models["Ticket"];
  children?: ReactNode;
}) {
  const time = new Date(ticket.confirmed_at);
  return (
    <article
      className="ticket"
      aria-label={`Ticket ${ticket.display_number}, table ${ticket.table_label}`}
    >
      <div className="ticket-meta">
        <strong>{ticket.display_number}</strong>
        <time dateTime={ticket.confirmed_at}>
          {time.toLocaleTimeString("en-IN", {
            hour: "2-digit",
            minute: "2-digit",
            timeZone: "Asia/Kolkata",
          })}{" "}
          IST
        </time>
      </div>
      <h3>Table {ticket.table_label}</h3>
      <div className="ticket-tags">
        <span>{ticket.status}</span>
        <span>{ticket.source} order</span>
      </div>
      <ul>
        {ticket.items.map((item) => (
          <li key={item.id}>
            <div className="ticket-line">
              <b>{item.quantity} ×</b> <strong>{item.name}</strong>
            </div>
            {item.instructions && <p>{item.instructions}</p>}
          </li>
        ))}
      </ul>
      {children}
    </article>
  );
}
export { OrderTicket };

const sample = "two chicken lollipops and one chicken biryani";

export function TableOrder({ id, back }: { id: string; back: () => void }) {
  const [params, setParams] = useSearchParams();
  const draftId = params.get("draft") || "";
  const connection = useKitchenFeed(id);
  const [closing, setClosing] = useState(false);
  const [closeError, setCloseError] = useState("");
  const [blockedClose, setBlockedClose] = useState(false);
  async function closeTable() {
    if (closing) return;
    setClosing(true);
    setCloseError("");
    setBlockedClose(false);
    try {
      await endSession(id);
      await queries.invalidateQueries({ queryKey: ["staff", "tables"] });
      back();
    } catch (e) {
      const current = e instanceof StaffRequestError ? e.current : undefined;
      if (current && "table_label" in current && "guest_count" in current) {
        queries.setQueryData(["staff", "session", id], current);
        setBlockedClose(true);
      } else setCloseError(failure(e));
    } finally {
      setClosing(false);
    }
  }
  const session = useQuery({
    queryKey: ["staff", "session", id],
    queryFn: ({ signal }) => getSession(id, signal),
  });
  const menu = useQuery({
    queryKey: ["staff", "menu"],
    queryFn: ({ signal }) => readStaff("/menu/items", signal),
  });
  const blockers =
    session.data?.tickets.filter((t) =>
      ["new", "preparing", "ready"].includes(t.status),
    ) ?? [];
  const draft = useQuery({
    queryKey: ["staff", "draft", draftId],
    enabled: !!draftId,
    queryFn: ({ signal }) => getDraft(draftId, signal),
  });
  const [mode, setMode] = useState<"typed" | "manual" | "sample" | null>(null);
  const [text, setText] = useState(""),
    [manual, setManual] = useState<Models["ManualItem"][]>([]);
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const lock = useRef(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const sentHeading = useRef<HTMLHeadingElement>(null);
  function choose(next: "typed" | "sample" | "manual") {
    setMode(next);
    setError("");
    setText(next === "sample" ? sample : "");
    setManual([]);
  }
  async function review() {
    if (!mode || lock.current) return;
    lock.current = true;
    setBusy(true);
    setError("");
    try {
      const next = await createDraft(
        id,
        mode === "manual"
          ? { source: mode, items: manual }
          : { source: mode, text: text.trim() },
      );
      queries.setQueryData(["staff", "draft", next.id], next);
      setParams({ session: id, draft: next.id });
    } catch (reason) {
      setError(failure(reason));
    } finally {
      setBusy(false);
      lock.current = false;
    }
  }
  const reviewDraft = draft.data?.session_id === id ? draft.data : undefined;
  const sent = reviewDraft?.status === "confirmed";
  useEffect(() => {
    if (sent) sentHeading.current?.focus();
    else if (!draftId) heading.current?.focus({ preventScroll: true });
  }, [id, draftId, session.isSuccess, sent]);
  const loading =
    session.isPending || menu.isPending || (draftId && draft.isPending);
  const loadError = session.error || menu.error || (draftId && draft.error);
  function orderMore() {
    setBlockedClose(false);
    setParams({ session: id });
    setMode(null);
    setError("");
  }
  function finish() {
    queries.setQueryData<Models["Draft"]>(
      ["staff", "draft", draftId],
      (old) => old && { ...old, status: "confirmed" },
    );
    void session.refetch();
  }
  return (
    <div className="workspace waiter active-table">
      <button className="back-link" onClick={back}>
        <ArrowLeft size={18} />
        Tables
      </button>
      <header className="table-header">
        <div>
          <h1 ref={heading} tabIndex={-1}>
            {session.data
              ? "Table " + session.data.table_label
              : "Table session"}
          </h1>
          {session.data && (
            <p>
              <Users size={16} /> {session.data.guest_count} guests ·{" "}
              {session.data.status === "active"
                ? "Active session"
                : "Ended session"}
            </p>
          )}
        </div>
        <ReceiptText size={28} />
      </header>
      {loading && <p role="status">Loading table…</p>}
      {loadError && (
        <div className="inline-error" role="alert">
          {failure(loadError)}{" "}
          <button
            onClick={() => {
              if (session.error) void session.refetch();
              if (menu.error) void menu.refetch();
              if (draft.error) void draft.refetch();
            }}
          >
            Retry
          </button>
        </div>
      )}
      {!loading && !loadError && session.data && menu.data && (
        <>
          {sent ? (
            <section className="sent-note" role="status">
              <CircleCheck size={30} />
              <h2 tabIndex={-1} ref={sentHeading}>
                Sent to kitchen
              </h2>
              <p>Your order is confirmed.</p>
              <button className="secondary-action" onClick={orderMore}>
                Another order <Plus size={17} />
              </button>
            </section>
          ) : draftId ? (
            reviewDraft ? (
              <DraftReview
                key={reviewDraft.id}
                initial={reviewDraft}
                menu={menu.data.items}
                tickets={session.data.tickets}
                onSent={finish}
                onRecording={recording => setParams({ session: id, recording })}
              />
            ) : (
              <p className="inline-error" role="alert">
                This draft belongs to another table session.
              </p>
            )
          ) : (
            session.data.status === "active" && (
              <section className="order-card compose-card">
                <div className="section-title">
                  <h2>New order</h2>
                  <ClipboardList size={20} />
                </div>
                <div className="order-pad">
                  <VoiceCapture sessionId={id} selected={params.get("recording")}
                    onDraft={draft => setParams({ session: id, draft })}
                    onNew={() => setParams({ session: id })} />
                  <div className="entry-methods">
                    {(
                      [
                        ["sample", "Use sample transcript", ClipboardList],
                        ["typed", "Type order", MessageSquare],
                        ["manual", "Add menu items", BookOpen],
                      ] as const
                    ).map(([value, label, Icon]) => (
                      <button
                        key={value}
                        disabled={busy}
                        aria-pressed={mode === value}
                        onClick={() => choose(value)}
                      >
                        <Icon size={18} />
                        {label}
                      </button>
                    ))}
                  </div>
                  {mode && (
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        void review();
                      }}
                    >
                      <fieldset disabled={busy}>
                        {mode === "manual" ? (
                          <>
                            <MenuPicker
                              menu={menu.data.items}
                              onAdd={(itemId) =>
                                setManual((existing) => {
                                  const found = existing.find(
                                    (item) => item.menu_item_id === itemId,
                                  );
                                  return found
                                    ? existing.map((item) =>
                                        item === found
                                          ? {
                                              ...item,
                                              quantity: Math.min(
                                                50,
                                                item.quantity + 1,
                                              ),
                                            }
                                          : item,
                                      )
                                    : [
                                        ...existing,
                                        { menu_item_id: itemId, quantity: 1 },
                                      ];
                                })
                              }
                            />
                            {manual.length > 0 && (
                              <ul className="manual-list">
                                {manual.map((item) => (
                                  <li key={item.menu_item_id}>
                                    {item.quantity} ×{" "}
                                    {
                                      menu.data.items.find(
                                        (m) => m.id === item.menu_item_id,
                                      )?.name
                                    }
                                    <button
                                      type="button"
                                      className="text-action"
                                      onClick={() =>
                                        setManual(
                                          manual.filter(
                                            (line) => line !== item,
                                          ),
                                        )
                                      }
                                    >
                                      Remove
                                    </button>
                                  </li>
                                ))}
                              </ul>
                            )}
                          </>
                        ) : (
                          <label>
                            Transcript
                            <textarea
                              aria-label="Transcript"
                              rows={3}
                              value={text}
                              required
                              onChange={(e) => setText(e.target.value)}
                              placeholder="What did the table order?"
                            />
                          </label>
                        )}
                        {error && (
                          <p role="alert" className="inline-error">
                            {error}
                          </p>
                        )}
                        <button
                          className="primary"
                          disabled={
                            busy ||
                            (mode === "manual" ? !manual.length : !text.trim())
                          }
                        >
                          {busy ? "Preparing draft…" : "Review draft"}{" "}
                          <ArrowRight size={18} />
                        </button>
                      </fieldset>
                    </form>
                  )}
                </div>
              </section>
            )
          )}
          {session.data.tickets.length > 0 && (
            <section className="session-tickets">
              <h2>Current tickets</h2>
              {session.data.tickets.map((ticket) => (
                <OrderTicket key={ticket.id} ticket={ticket} />
              ))}
            </section>
          )}
          {session.data.status === "active" && (
            <section className="end-table">
              <p>{connection}</p>
              {blockedClose && blockers.length > 0 && (
                <p className="inline-error" role="alert">
                  Complete active kitchen tickets before closing.{" "}
                  {blockers
                    .map((t) => t.display_number + " (" + t.status + ")")
                    .join(", ")}
                </p>
              )}
              {closeError && (
                <p className="inline-error" role="alert">
                  {closeError}
                </p>
              )}
              <button
                className="secondary-action"
                disabled={closing}
                onClick={() => void closeTable()}
              >
                End session
              </button>
            </section>
          )}
        </>
      )}
    </div>
  );
}
