import { useCallback, useEffect, useRef, useState } from "react";
import { queries, useSession } from "../entry/session";
import { failure } from "../service/orderApi";
import { changeSlot, readSlot, uploadKey, type ClipSlot } from "./clipQueue";
import { Microphone } from "./Microphone";
import { RecordingReview } from "./RecordingReview";
import { upload } from "./recordingApi";
import "./voice.css";

type Props = { sessionId: string; selected: string | null; onDraft: (id: string) => void; onNew: () => void };
export function VoiceCapture(props: Props) {
  const principal = useSession()?.principal;
  if (!principal) return null;
  const scope = [principal.restaurant_id, principal.id, props.sessionId].join("/");
  return <CaptureSlot key={scope} scope={scope} {...props} />;
}

function CaptureSlot({ scope, sessionId, selected, onDraft, onNew }: Props & { scope: string }) {
  const [slot, setSlot] = useState<ClipSlot>();
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [unsaved, setUnsaved] = useState<Blob>();
  const mounted = useRef(false);
  const sending = useRef(false);
  const queuedTitle = useRef<HTMLHeadingElement>(null);
  useEffect(() => { if (slot?.audio) queuedTitle.current?.focus({ preventScroll: true }); }, [slot]);
  const deliver = useCallback(async (clip: ClipSlot) => {
    if (!clip.audio || sending.current) return;
    sending.current = true;
    setBusy(true);
    setError("");
    try {
      const row = await upload(sessionId, clip.key, clip.audio);
      const receipt: ClipSlot = { scope, key: clip.key, recordingId: row.id };
      await changeSlot(scope, receipt, clip.key);
      if (mounted.current) {
        queries.setQueryData(["staff", "recording", row.id], row);
        setSlot(receipt);
      }
    } catch (reason) { if (mounted.current) setError(failure(reason)); }
    finally { sending.current = false; if (mounted.current) setBusy(false); }
  }, [scope, sessionId]);
  useEffect(() => {
    let current = true;
    mounted.current = true;
    readSlot(scope).then(existing => {
      if (!current) return;
      setSlot(existing);
      if (existing?.audio && navigator.onLine) void deliver(existing);
    }).catch(() => { if (current) setError("Browser storage is unavailable. Allow site storage to queue a recording."); })
      .finally(() => { if (current) setReady(true); });
    return () => { current = false; mounted.current = false; };
  }, [scope, deliver]);
  useEffect(() => {
    const reconnect = () => { if (slot?.audio) void deliver(slot); };
    window.addEventListener("online", reconnect);
    return () => window.removeEventListener("online", reconnect);
  }, [slot, deliver]);
  async function keep(audio: Blob) {
    if (!audio.size) { setError("Choose a nonempty audio clip."); return; }
    if (audio.size > 16 * 1024 * 1024) { setError("Choose a clip of 16 MiB or less."); return; }
    const next = { scope, key: uploadKey(), audio };
    try {
      await changeSlot(scope, next);
      if (!mounted.current) return;
      setUnsaved(undefined);
      setSlot(next);
      if (navigator.onLine) await deliver(next);
    } catch (reason) { setUnsaved(audio); setError(failure(reason)); }
  }
  async function clear() {
    try {
      // Forget the local receipt or explicitly discard queued bytes. Server audio
      // stays with its original recording and can be deleted by the owner.
      if (slot && (!selected || slot.recordingId === selected)) {
        await changeSlot(scope, undefined, slot.key);
        setSlot(undefined);
      }
      setUnsaved(undefined);
      setError("");
      onNew();
    } catch (reason) { setError(failure(reason)); }
  }
  const recording = selected || slot?.recordingId;
  return <div className="voice-capture">
    {error && <p className="inline-error" role="alert">{error}</p>}
    {unsaved ? <div className="capture-box"><p>This clip is still in this tab. Save it before leaving.</p>
      <button className="secondary-action" onClick={() => void keep(unsaved)}>Retry saving clip</button></div>
    : recording ? <>
      <RecordingReview id={recording} sessionId={sessionId} onDraft={onDraft} />
      <button className="text-action" onClick={() => void clear()}>Start another recording</button>
    </> : slot?.audio ? <div className="capture-box">
      <h3 tabIndex={-1} ref={queuedTitle}>Audio queued</h3><p role="status">{busy ? "Uploading recording…" : "This device has your clip. Upload when connected."}</p>
      <div className="flow-actions">
        <button className="primary" disabled={busy} onClick={() => void deliver(slot)}>Retry upload</button>
        <button className="text-action" disabled={busy} onClick={() => void clear()}>Discard queued clip</button>
      </div>
    </div> : ready ? <Microphone onClip={audio => void keep(audio)} /> : <p role="status">Checking for a saved clip…</p>}
  </div>;
}
