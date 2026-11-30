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
  onSent,
}: {
  initial: Models["Draft"];
  menu: Models["MenuItem"][];
  onSent: () => void;
}) {
  const [draft, setDraft] = useState(initial);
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
  const unsupported = draft.operations.some((op) => op.type !== "add_item");
  const invalid = lines.some(
    (line) =>
      !Number.isInteger(line.quantity) ||
      line.quantity < 1 ||
      line.quantity > 50,
  );
  function apply(next: Models["Draft"]) {
    setDraft(next);
    setLines(
      next.operations.filter((op): op is Line => op.type === "add_item"),
    );
    setTranscript(next.text);
    setResolved([]);
    setDirty(false);
    setEditingText(false);
  }
  function change(next: Line[]) {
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
      if (reason instanceof StaffRequestError && reason.status === 409) {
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
        operations: lines,
        resolved_issue_ids: resolved,
      });
      apply(reviewed);
      if (
        reviewed.issues.length ||
        !reviewed.operations.length ||
        reviewed.operations.some((op) => op.type !== "add_item")
      )
        return;
    }
    setUncertain(true);
    await confirmDraft(reviewed.id, reviewed.revision);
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
    !lines.length ||
    invalid ||
    !!remaining.length ||
    editingText ||
    unsupported;
  return (
    <section className="review-form" aria-label="Draft review">
      <div className="flow-title">
        <span className="draft-badge">Draft · {draft.source}</span>
        <h2 ref={title} tabIndex={-1}>
          Review order
        </h2>
        <p>Check each dish before sending it to the kitchen.</p>
      </div>
      <fieldset disabled={busy || uncertain} className="review-editors">
        {draft.source !== "manual" && (
          <section className="order-card">
            <div className="section-title">
              <h3>Transcript</h3>
              {!editingText && (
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
        <section className="order-card">
          <div className="section-title">
            <h3>Dishes</h3>
            <span className="count-chip">{lines.length}</span>
          </div>
          {lines.length === 0 && (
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
      {unsupported && (
        <p role="alert" className="inline-error">
          This draft contains changes to a sent ticket. Review it in the ticket
          change workflow.
        </p>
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
              : lines.length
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
