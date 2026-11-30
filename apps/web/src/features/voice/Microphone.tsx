import { useEffect, useRef, useState } from "react";
import { Mic, Square, Upload } from "lucide-react";

const captureSupported = () => window.isSecureContext && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== "undefined";

function Meter({ stream }: { stream: MediaStream }) {
  const bar = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!window.AudioContext) return;
    const context = new AudioContext();
    const analyser = context.createAnalyser();
    analyser.fftSize = 256;
    context.createMediaStreamSource(stream).connect(analyser);
    const samples = new Uint8Array(analyser.fftSize);
    const timer = window.setInterval(() => {
      analyser.getByteTimeDomainData(samples);
      const energy = samples.reduce((sum, value) => sum + ((value - 128) / 128) ** 2, 0);
      if (bar.current) bar.current.style.transform = "scaleX(" + Math.min(1, 3 * Math.sqrt(energy / samples.length)) + ")";
    }, 100);
    return () => { window.clearInterval(timer); void context.close(); };
  }, [stream]);
  return <span aria-hidden="true" className="capture-meter" data-testid="capture-meter"><span ref={bar} /></span>;
}

export function Microphone({ onClip }: { onClip: (file: Blob) => void }) {
  const [stream, setStream] = useState<MediaStream | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [waiting, setWaiting] = useState(false);
  const [error, setError] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const active = useRef(true);
  const input = useRef<HTMLInputElement>(null);
  const pending = useRef(false);
  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
      const current = recorder.current;
      if (current) {
        current.onstop = null;
        if (current.state !== "inactive") current.stop();
        current.stream.getTracks().forEach(track => track.stop());
      }
    };
  }, []);
  useEffect(() => {
    if (!stream) return;
    const start = Date.now();
    const timer = window.setInterval(() => setElapsed(Math.floor((Date.now() - start) / 1000)), 250);
    const limit = window.setTimeout(() => {
      if (recorder.current?.state === "recording") recorder.current.stop();
    }, 179000);
    return () => { window.clearInterval(timer); window.clearTimeout(limit); };
  }, [stream]);
  async function record() {
    if (recorder.current?.state === "recording") { recorder.current.stop(); return; }
    if (pending.current) return;
    pending.current = true;
    setWaiting(true);
    setError("");
    let device: MediaStream | undefined;
    try {
      device = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!active.current) { device.getTracks().forEach(track => track.stop()); return; }
      const mimeType = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus"]
        .find(type => MediaRecorder.isTypeSupported(type));
      const reader = new MediaRecorder(device, mimeType ? { mimeType } : undefined);
      const chunks: BlobPart[] = [];
      recorder.current = reader;
      reader.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
      reader.onstop = () => {
        reader.stream.getTracks().forEach(track => track.stop());
        recorder.current = null;
        if (!active.current) return;
        setStream(null);
        if (chunks.length) onClip(new Blob(chunks, { type: reader.mimeType }));
        else setError("The microphone produced an empty clip. Record again or upload audio.");
      };
      reader.onerror = () => setError("Microphone capture was interrupted. Check the clip before continuing.");
      reader.start(500);
      setElapsed(0);
      setStream(device);
    } catch (reason) {
      device?.getTracks().forEach(track => track.stop());
      if (active.current) setError(reason instanceof DOMException && reason.name === "NotAllowedError"
        ? "Microphone permission was denied. Upload audio, type the order, or use the sample."
        : "The microphone could not start. Check the device or upload an audio file.");
    } finally {
      pending.current = false;
      if (active.current) setWaiting(false);
    }
  }
  return <section className="capture-box" aria-label="Record an order">
    <div className="capture-heading"><Mic size={20} /><h3>Record an order</h3></div>
    <p>Record a consenting teammate for up to three minutes, or upload a clip up to 16 MiB.</p>
    {captureSupported() ? <button type="button" className={"primary capture-action" + (stream ? " recording" : "")}
      onClick={() => void record()} aria-disabled={waiting}>
      {stream ? <Square size={16} /> : <Mic size={18} />}
      {stream ? "Stop recording" : waiting ? "Opening microphone…" : "Start recording"}
    </button> : <p>Microphone recording requires a supported browser on HTTPS or localhost. You can upload a clip here.</p>}
    {stream && <div className="capture-live">
      <span className="record-dot" /> <strong>Recording</strong><Meter stream={stream} />
      <span aria-label="Recording duration">{Math.floor(elapsed / 60)}:{String(elapsed % 60).padStart(2, "0")}</span>
    </div>}
    {error && <p role="alert" className="inline-error">{error}</p>}
    <input hidden ref={input} type="file" aria-label="Choose audio file" accept="audio/*,.webm,.m4a" onChange={event => {
      const file = event.target.files?.[0];
      if (file) onClip(file);
      event.target.value = "";
    }} />
    <button className="text-action" disabled={!!stream || waiting} onClick={() => input.current?.click()}><Upload size={16} /> Upload audio</button>
  </section>;
}
