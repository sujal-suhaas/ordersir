import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Check,
  CircleCheck,
  Plus,
  Send,
  Trash2,
} from "lucide-react";
import { StaffRequestError } from "../entry/session";
import {
  confirmDraft,
  editDraft,
  failure,
  getDraft,
  type Models,
} from "./orderApi";
import { MenuPicker } from "./MenuPicker";
import { Playback } from "../voice/RecordingReview";

type Line = Models["AddItem"];
const newLine = (id: string): Line => ({
  type: "add_item",
  menu_item_id: id,
  quantity: 1,
  instructions: "",
});
export function DraftReview({
  initial,
  menu,
  tickets,
  onSent,
  onRecording,
}: {
  initial: Models["Draft"];
  menu: Models["MenuItem"][];
  tickets: Models["Ticket"][];
  onSent: () => void;
  onRecording: (id: string) => void;
}) {
  const [draft, setDraft] = useState(initial);
  const [warning, setWarning] = useState("");
  const [ack, setAck] = useState(false);
  const [stale, setStale] = useState(false);
  const [lines, setLines] = useState(
    initial.operations.filter((op): op is Line => op.type === "add_item"),
  );
  const [resolved, setResolved] = useState<string[]>([]);
  const [transcript, setTranscript] = useState(initial.text);
  const [editingText, setEditingText] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const lock = useRef(false);
  const title = useRef<HTMLHeadingElement>(null);
  const transcriptInput = useRef<HTMLTextAreaElement>(null);
  const editButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    title.current?.focus();
  }, []);
  useEffect(() => {
    if (editingText) transcriptInput.current?.focus();
  }, [editingText]);
  const remaining = draft.issues.filter(
    (issue) => !resolved.includes(issue.id),
  );
  const changes = draft.operations.filter((op) => op.type !== "add_item");
  const targets = tickets.flatMap((ticket) =>
    ticket.items.map((item) => ({ item, ticket })),
  );
  const affectsTerminal = changes.some((op) =>
    targets.some(
      (t) =>
        t.item.id === op.target_order_item_id &&
        ["ready", "served"].includes(t.ticket.status),
    ),
  );
  const invalid = lines.some(
    (line) =>
      !Number.isInteger(line.quantity) ||
      line.quantity < 1 ||
      line.quantity > 50,
  );
  function apply(next: Models["Draft"]) {
    setDraft(next);
    setWarning("");
    setAck(false);
    setStale(false);
    setLines(
      next.operations.filter((op): op is Line => op.type === "add_item"),
    );
    setTranscript(next.text);
    setResolved([]);
    setDirty(false);
    setEditingText(false);
  }
  function change(next: Line[]) {
    setWarning("");
    setAck(false);
    setLines(next);
    setDirty(true);
    setError("");
  }
  async function run(action: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (reason) {
      if (
        reason instanceof StaffRequestError &&
        reason.code === "preparing_acknowledgment_required"
      ) {
        setWarning(reason.message);
        setAck(false);
      } else if (
        reason instanceof StaffRequestError &&
        reason.code === "stale_ticket"
      ) {
        setStale(true);
        setError(reason.message);
      } else if (reason instanceof StaffRequestError && reason.status === 409) {
        try {
          const latest = await getDraft(draft.id);
          if (latest.status === "confirmed") {
            onSent();
            return;
          }
          apply(latest);
          setUncertain(false);
          setError(
            reason.message + " Review the current draft before sending.",
          );
        } catch (reloadError) {
          setError(failure(reloadError));
        }
      } else {
        setError(failure(reason));
      }
      if (reason instanceof StaffRequestError && reason.status < 500)
        setUncertain(false);
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  async function send() {
    let reviewed = draft;
    if (dirty) {
      reviewed = await editDraft(draft.id, {
        revision: draft.revision,
        operations: [...lines, ...changes],
        resolved_issue_ids: resolved,
      });
      apply(reviewed);
      if (reviewed.issues.length || !reviewed.operations.length) return;
    }
    setUncertain(true);
    await confirmDraft(reviewed.id, reviewed.revision, ack);
    onSent();
  }
  function resolve(issueId: string, itemId?: string) {
    if (itemId) change([...lines, newLine(itemId)]);
    setResolved([...resolved, issueId]);
    setDirty(true);
  }
  if (initial.status === "confirmed" || draft.status === "confirmed")
    return (
      <div role="status" className="sent-note">
        <CircleCheck />
        <h2>Sent to kitchen</h2>
      </div>
    );
  if (draft.status === "discarded")
    return (
      <p role="status" className="inline-error">
        This draft was discarded. Return to the table to start another order.
      </p>
    );
  const blocked =
    busy ||
    (!lines.length && !changes.length) ||
    invalid ||
    !!remaining.length ||
    editingText ||
    stale ||
    (!!warning && !ack);
  return (
    <section className="review-form" aria-label="Draft review">
      <div className="flow-title">
        <span className="draft-badge">Draft · {draft.source}</span>
        <h2 ref={title} tabIndex={-1}>
          Review order
        </h2>
        <p>
          {changes.length
            ? "Review the proposed changes before updating the kitchen."
            : "Check each dish before sending it to the kitchen."}
        </p>
      </div>
      <fieldset disabled={busy || uncertain} className="review-editors">
        {draft.source !== "manual" && (
          <section className="order-card">
            <div className="section-title">
              <h3>Transcript</h3>
              {draft.recording_id && <button className="text-action" onClick={() => onRecording(draft.recording_id!)}>
                Correct recording transcript
              </button>}
              {!editingText && !draft.recording_id && (
                <button
                  ref={editButton}
                  className="text-action"
                  onClick={() => {
                    setTranscript(draft.text);
                    setEditingText(true);
                  }}
                >
                  Edit transcript
                </button>
              )}
            </div>
            {draft.recording_id && <div className="order-pad"><Playback id={draft.recording_id} /></div>}
            {editingText ? (
              <div className="order-pad">
                <label>
                  Transcript
                  <textarea
                    aria-label="Transcript"
                    ref={transcriptInput}
                    value={transcript}
                    onChange={(e) => setTranscript(e.target.value)}
                  />
                </label>
                <p className="field-help">
                  Updating the transcript replaces your current dish edits.
                </p>
                <div className="flow-actions">
                  <button
                    className="secondary-action"
                    onClick={() => {
                      setEditingText(false);
                      requestAnimationFrame(() => editButton.current?.focus());
                    }}
                  >
                    Cancel
                  </button>
                  <button
                    disabled={!transcript.trim()}
                    className="secondary-action"
                    onClick={() =>
                      void run(async () =>
                        apply(
                          await editDraft(draft.id, {
                            revision: draft.revision,
                            text: transcript.trim(),
                          }),
                        ),
                      )
                    }
                  >
                    Update transcript
                  </button>
                </div>
              </div>
            ) : (
              <p className="transcript-copy" dir="auto">
                {draft.text}
              </p>
            )}
          </section>
        )}
        {remaining.map((issue) => (
          <section
            className="issue-card"
            key={issue.id}
            aria-label={"Review " + issue.mention}
          >
            <h3>
              <AlertCircle size={18} />
              Check “{issue.mention}”
            </h3>
            <p>{issue.message}</p>
            {issue.target_order_item_ids.length > 0 && (
              <div className="target-choices">
                <p>
                  Specify the dish and ticket in the transcript to review the
                  change.
                </p>
                <ul>
                  {targets
                    .filter((row) =>
                      issue.target_order_item_ids.includes(row.item.id),
                    )
                    .map(({ item, ticket }) => (
                      <li key={item.id}>
                        {ticket.display_number} · {item.quantity} × {item.name}
                      </li>
                    ))}
                </ul>
                <button
                  className="secondary-action"
                  onClick={() => {
                    setTranscript(draft.text);
                    setEditingText(true);
                  }}
                >
                  Correct transcript
                </button>
              </div>
            )}
            <div className="flow-actions">
              {issue.candidate_menu_item_ids.map((id) => {
                const candidate = menu.find(
                  (item) => item.id === id && item.available,
                );
                return (
                  candidate && (
                    <button
                      className="secondary-action"
                      key={id}
                      onClick={() => resolve(issue.id, id)}
                    >
                      Use {candidate.name}
                    </button>
                  )
                );
              })}
              <button className="text-action" onClick={() => resolve(issue.id)}>
                Remove mention
              </button>
            </div>
          </section>
        ))}
        {changes.length > 0 && (
          <section className="order-card">
            <div className="section-title">
              <h3>Ticket changes</h3>
            </div>
            {changes.map((op, i) => {
              const target = targets.find(
                (row) => row.item.id === op.target_order_item_id,
              );
              const replacement =
                "menu_item_id" in op
                  ? menu.find((x) => x.id === op.menu_item_id)?.name
                  : undefined;
              return (
                <div className="change-proposal" key={i}>
                  <strong>{target?.item.name || "Previously sent dish"}</strong>
                  <p>
                    {op.type === "replace_item"
                      ? "Replace with " +
                        op.quantity +
                        " × " +
                        (replacement ?? "Menu item")
                      : op.type === "remove_item"
                        ? "Remove from ticket"
                        : op.type === "change_quantity"
                          ? "Change quantity to " + op.quantity
                          : "Update instructions"}
                  </p>
                  {"instructions" in op && (
                    <p>
                      {op.instructions ||
                        (op.type === "set_instructions"
                          ? "Clear cooking instructions"
                          : "")}
                    </p>
                  )}
                  {target && (
                    <small>
                      {target.ticket.display_number} · {target.ticket.status}
                    </small>
                  )}
                </div>
              );
            })}
            {affectsTerminal && (
              <p className="terminal-notice">
                Ready and served tickets keep their original items. A
                replacement will go to the kitchen on a new ticket.
              </p>
            )}
          </section>
        )}
        <section className="order-card">
          <div className="section-title">
            <h3>{changes.length ? "Additional dishes" : "Dishes"}</h3>
            <span className="count-chip">{lines.length}</span>
          </div>
          {lines.length === 0 && !changes.length && (
            <p className="order-pad">
              Choose a menu item or resolve a mention to add a dish.
            </p>
          )}
          {lines.map((line, index) => {
            const name =
              menu.find((item) => item.id === line.menu_item_id)?.name ??
              "Menu item";
            const update = (delta: Partial<Line>) =>
              change(
                lines.map((value, i) =>
                  i === index ? { ...value, ...delta } : value,
                ),
              );
            return (
              <fieldset key={index} className="dish-line" aria-label={name}>
                <div className="dish-head">
                  <strong>{name}</strong>
                  <button
                    aria-label={"Remove " + name}
                    onClick={() => change(lines.filter((_, i) => i !== index))}
                  >
                    <Trash2 size={17} />
                  </button>
                </div>
                <div className="dish-fields">
                  <label>
                    Quantity
                    <input
                      aria-label={"Quantity for " + name}
                      type="number"
                      min={1}
                      max={50}
                      step={1}
                      inputMode="numeric"
                      value={line.quantity || ""}
                      onChange={(e) =>
                        update({ quantity: Number(e.target.value) })
                      }
                    />
                  </label>
                  <label>
                    Instructions
                    <input
                      aria-label={"Instructions for " + name}
                      placeholder="Optional"
                      value={line.instructions}
                      onChange={(e) => update({ instructions: e.target.value })}
                    />
                  </label>
                </div>
              </fieldset>
            );
          })}
          <div className="order-pad">
            <button
              className="secondary-action"
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen(!menuOpen)}
            >
              <Plus size={17} />
              Add menu item
            </button>
            {menuOpen && (
              <MenuPicker
                menu={menu}
                onAdd={(id) => change([...lines, newLine(id)])}
              />
            )}
          </div>
        </section>
      </fieldset>
      {invalid && (
        <p role="alert" className="inline-error">
          Enter a whole quantity between 1 and 50 for every dish.
        </p>
      )}
      {warning && (
        <div className="change-alert" role="alert">
          <h3>Ticket is preparing</h3>
          <p>{warning}</p>
          <label className="ack-warning">
            <input
              type="checkbox"
              disabled={busy || uncertain}
              checked={ack}
              onChange={(e) => setAck(e.target.checked)}
            />
            I acknowledge the change to a preparing ticket
          </label>
        </div>
      )}
      {stale && (
        <button
          className="secondary-action"
          disabled={busy}
          onClick={() =>
            void run(async () => {
              const latest = await getDraft(draft.id);
              if (latest.status === "confirmed") {
                onSent();
                return;
              }
              apply(
                await editDraft(latest.id, {
                  revision: latest.revision,
                  text: latest.text,
                }),
              );
            })
          }
        >
          Refresh draft for review
        </button>
      )}
      {error && (
        <p role="alert" className="inline-error">
          {error}
        </p>
      )}
      <div className="confirm-area">
        <p>
          {uncertain && !busy
            ? "Delivery is unconfirmed. Retry to check the same ticket."
            : remaining.length
              ? "Resolve all flagged mentions before sending."
              : lines.length || changes.length
                ? "Only confirmed dishes appear in the kitchen."
                : "Add a dish before sending."}
        </p>
        <button
          className="primary"
          disabled={blocked}
          onClick={() => void run(send)}
        >
          {busy ? <Check size={18} /> : <Send size={18} />}{" "}
          {busy ? "Saving order…" : "Confirm and send"}
        </button>
      </div>
    </section>
  );
}
