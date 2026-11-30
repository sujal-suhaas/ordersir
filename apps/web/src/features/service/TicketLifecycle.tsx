import { useEffect, useRef, useState } from "react";
import { BellRing, Check, ChevronRight, X } from "lucide-react";
import { queries } from "../entry/session";
import {
  acknowledgeChange,
  advanceTicket,
  failure,
  type Models,
} from "./orderApi";

const stages = {
  new: { label: "Start preparing", next: "preparing" },
  preparing: { label: "Mark ready", next: "ready" },
  ready: { label: "Mark served", next: "served" },
} as const;

function itemText(item: Models["OrderItem"] | null) {
  return item
    ? `${item.quantity} × ${item.name}${item.instructions ? " · " + item.instructions : ""}`
    : "";
}

function ChangeDiff({ change }: { change: Models["TicketChange"] }) {
  return (
    <ul className="change-lines">
      {change.items.map((item, index) => (
        <li key={index}>
          {item.before && (
            <div>
              <span>Before</span> <del>{itemText(item.before)}</del>
            </div>
          )}
          {item.after && (
            <div>
              <span>After</span> <strong>{itemText(item.after)}</strong>
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}

export function TicketActions({
  ticket,
  onOpen,
}: {
  ticket: Models["Ticket"];
  onOpen?: () => void;
}) {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const lock = useRef(false);
  const next = stages[ticket.status as keyof typeof stages];
  async function act(action: () => Promise<Models["Ticket"]>) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setError("");
    try {
      const updated = await action();
      queries.setQueryData<Models["KitchenQueue"]>(
        ["staff", "kitchen"],
        (old) =>
          old && {
            ...old,
            tickets: old.tickets.map((row) =>
              row.id === updated.id && row.version <= updated.version
                ? updated
                : row,
            ),
          },
      );
    } catch (e) {
      setError(failure(e));
    } finally {
      void queries.invalidateQueries({ queryKey: ["staff", "kitchen"] });
      setBusy(false);
      lock.current = false;
    }
  }
  return (
    <div className="ticket-actions">
      {error && (
        <p role="alert" className="inline-error">
          {error}
        </p>
      )}
      {ticket.unacknowledged_changes.length > 0 && (
        <section className="change-alert">
          <h4>
            <BellRing size={16} />
            Order changed
          </h4>
          {ticket.unacknowledged_changes.map((change) => (
            <div key={change.event_id}>
              <ChangeDiff change={change} />
              {!onOpen && (
                <button
                  className="secondary-action"
                  disabled={busy}
                  onClick={() =>
                    void act(() =>
                      acknowledgeChange(ticket.id, change.event_id),
                    )
                  }
                >
                  <Check size={16} />
                  Acknowledge change
                </button>
              )}
            </div>
          ))}
        </section>
      )}
      {onOpen && (
        <button className="ticket-view" onClick={onOpen}>
          View ticket <ChevronRight size={16} />
        </button>
      )}
      {next && (
        <button
          className="primary"
          disabled={busy}
          onClick={() => void act(() => advanceTicket(ticket, next.next))}
        >
          {next.label}
        </button>
      )}
    </div>
  );
}

export function TicketDetail({
  ticket,
  onClose,
}: {
  ticket: Models["Ticket"];
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null),
    close = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const el = dialog.current;
    el?.showModal();
    close.current?.focus();
    return () => {
      el?.close();
    };
  }, []);
  return (
    <dialog
      className="ticket-dialog"
      ref={dialog}
      aria-labelledby="ticket-detail-title"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      <div className="ticket-detail-head">
        <div>
          <p>{ticket.display_number}</p>
          <h2 id="ticket-detail-title">Table {ticket.table_label}</h2>
        </div>
        <button ref={close} onClick={onClose} aria-label="Close ticket">
          <X size={21} />
        </button>
      </div>
      <p className="detail-stage">
        {ticket.status} · {ticket.source} order
      </p>
      <p className="detail-time">
        Confirmed{" "}
        {new Date(ticket.confirmed_at).toLocaleString("en-IN", {
          timeZone: "Asia/Kolkata",
        })}{" "}
        IST
      </p>
      <ul className="detail-dishes">
        {ticket.items.map((item) => (
          <li key={item.id}>
            <b>{item.quantity} ×</b>
            <div>
              <strong>{item.name}</strong>
              {item.instructions && <p>{item.instructions}</p>}
            </div>
          </li>
        ))}
      </ul>
      <TicketActions ticket={ticket} />
    </dialog>
  );
}
