import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Headphones } from "lucide-react";
import { queries, StaffRequestError } from "../entry/session";
import { useConfig } from "../../shared/ServiceNotices";
import { failure, type Models } from "../service/orderApi";
import { getAudio, getRecording, reprocess, saveTranscript } from "./recordingApi";

export function Playback({ id }: { id: string }) {
  const [load, setLoad] = useState(false);
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const player = useRef<HTMLAudioElement>(null);
  useEffect(() => { if (url) player.current?.focus(); }, [url]);
  useEffect(() => {
    if (!load) return;
    let alive = true;
    let objectUrl = "";
    getAudio(id).then(blob => {
      if (alive) { objectUrl = URL.createObjectURL(blob); setUrl(objectUrl); }
    }).catch(reason => { if (alive) { setError(failure(reason)); setLoad(false); } });
    return () => { alive = false; if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [id, load]);
  return <div className="voice-playback">
    {url ? <audio ref={player} tabIndex={0} controls src={url} preload="metadata" aria-label="Recorded order audio" />
      : <button className="text-action" disabled={load} onClick={() => { setError(""); setLoad(true); }}>
        <Headphones size={17} />{load ? "Loading playback…" : "Load playback"}
      </button>}
    {error && <p role="alert">{error}</p>}
  </div>;
}

type Recording = Models["Recording"];
const working = (row?: Recording) => row?.status === "uploaded" || row?.status === "processing";

function TranscriptForm({ row, onDraft }: { row: Recording; onDraft: (id: string) => void }) {
  const config = useConfig();
  const keyMissing = config.data?.speech.provider_status === "key_missing";
  const [text, setText] = useState(row.transcript?.text ?? "");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const key = ["staff", "recording", row.id];
  const pending = useRef(false);
  async function submit(action: "draft" | "retry") {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError("");
    try {
      if (action === "draft" && row.draft_id && text.trim() === row.transcript?.text) {
        onDraft(row.draft_id);
        return;
      }
      const next = action === "retry" ? await reprocess(row.id)
        : await saveTranscript(row.id, text.trim(), row.transcript?.version ?? 0);
      queries.setQueryData(key, next);
      if (action === "draft" && next.draft_id && !working(next)) onDraft(next.draft_id);
    } catch (reason) {
      if (reason instanceof StaffRequestError && reason.status === 409) {
        void queries.invalidateQueries({ queryKey: key });
      }
      setError(failure(reason));
    } finally { setBusy(false); pending.current = false; }
  }
  return <>
    {keyMissing && !row.transcript && <p>Speech key not set. Play the clip and enter what you heard.</p>}
    {row.failure_message && <p role="status">{row.failure_message}</p>}
    {!!row.transcript?.segments.some(part => part.low_confidence) && <p>
      Check these words: {row.transcript.segments.filter(part => part.low_confidence).map((part, i) => <mark key={i}>{part.text} </mark>)}
    </p>}
    <label>Recording transcript
      <textarea rows={3} dir="auto" value={text} onChange={event => setText(event.target.value)} />
    </label>
    {error && <p role="alert" className="inline-error">{error}</p>}
    <button className="primary" disabled={busy || !text.trim()} onClick={() => void submit("draft")}>Review recorded order</button>
    {!keyMissing && (row.status === "failed" || row.status === "awaiting_transcript") &&
      <button className="text-action" disabled={busy} onClick={() => void submit("retry")}>Retry transcription</button>}
  </>;
}

export function RecordingReview({ id, sessionId, onDraft }: { id: string; sessionId: string; onDraft: (id: string) => void }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus({ preventScroll: true }); }, [id]);
  const recording = useQuery({
    queryKey: ["staff", "recording", id],
    queryFn: ({ signal }) => getRecording(id, signal),
    refetchInterval: query => working(query.state.data) ? 850 : false,
  });
  const row = recording.data;
  return <section className="capture-box" aria-label="Saved recording">
    <h3 ref={heading} tabIndex={-1}>Recorded order</h3>
    {recording.error && <p role="alert">{failure(recording.error)} <button className="text-action" onClick={() => void recording.refetch()}>Reload recording</button></p>}
    {!row && !recording.error && <p role="status">Loading recording…</p>}
    {row && (row.session_id !== sessionId ? <p role="alert">This recording belongs to a different table session.</p>
      : row.status === "deleted" ? <p>This recording was deleted.</p>
      : <>
        <p>Audio saved to {row.storage_backend === "local" ? "local storage" : "private storage"}.</p>
        <details><summary>Recording details</summary><p>Recording ID for owner deletion</p><code>{id}</code></details>
        <Playback id={id} />
        {working(row) ? <p role="status">Processing recording…</p>
          : <TranscriptForm key={row.id + "-" + (row.transcript?.version ?? 0)} row={row} onDraft={onDraft} />}
      </>)}
  </section>;
}
