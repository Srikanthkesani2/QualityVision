import { useEffect, useRef, useState } from "react";
import { Link } from "@tanstack/react-router";
import { API_BASE, api } from "@/lib/api";
import {
  automaticCapture,
  CAMERA_HEIGHT,
  CAMERA_INTERVAL_MS,
  CAMERA_LIMIT,
  CAMERA_WIDTH,
  grayscale,
} from "@/lib/camera";
import { Button } from "@/components/ui/button";
import { Notice, Panel } from "@/components/qv/kit";

type Capture = { engine: "general" | "specialized"; id: number };
type Props = {
  engine: Capture["engine"];
  batchId: number | null;
  ready: boolean;
  product?: string | undefined;
  prompt?: string | undefined;
};

const wait = () => new Promise((resolve) => setTimeout(resolve, 1000));

function cameraError(error: unknown) {
  switch (error instanceof DOMException ? error.name : "") {
    case "NotAllowedError":
    case "SecurityError":
      return "Camera permission was denied. Allow the camera for this localhost page, then retry.";
    case "NotFoundError":
    case "OverconstrainedError":
      return "No suitable camera is available. Check the device and retry.";
    case "NotReadableError":
      return "The camera is in use or unavailable. Close other camera apps and retry.";
    default:
      return error instanceof Error ? error.message : "Camera could not be started";
  }
}

export function WebcamInspection({ engine, batchId, ready, product, prompt }: Props) {
  const [active, setActive] = useState(false);
  const [starting, setStarting] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [inFlight, setInFlight] = useState(false);
  const [status, setStatus] = useState("Camera is off");
  const [error, setError] = useState("");
  const [recent, setRecent] = useState<Capture[]>([]);
  const [pending, setPending] = useState<Capture | null>(null);
  const video = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const alive = useRef(true);
  const generation = useRef(0);
  const busy = useRef(false);
  const previous = useRef<Uint8Array | null>(null);
  const background = useRef<Uint8Array | null>(null);
  const history = useRef<Uint8Array[]>([]);
  const submitted = useRef(0);
  const lastRequest = useRef(0);
  const sampleCanvas = useRef<HTMLCanvasElement | null>(null);
  const captureCanvas = useRef<HTMLCanvasElement | null>(null);

  function release() {
    generation.current++;
    stream.current?.getTracks().forEach((track) => track.stop());
    stream.current = null;
    if (video.current) video.current.srcObject = null;
  }

  async function refreshPending() {
    try {
      const queued = await api.pendingWebcam();
      if (alive.current) setPending(queued);
    } catch (error) {
      if (alive.current) setError(cameraError(error));
    }
  }

  useEffect(() => {
    alive.current = true;
    void refreshPending();
    function onPageHide() {
      release();
    }
    window.addEventListener("pagehide", onPageHide);
    return () => {
      alive.current = false;
      release();
      window.removeEventListener("pagehide", onPageHide);
    };
  }, []);

  async function start() {
    setError("");
    setStarting(true);
    const token = ++generation.current;
    try {
      const endpoint = new URL(API_BASE, window.location.href);
      if (!["127.0.0.1", "localhost", "[::1]"].includes(endpoint.hostname)) {
        throw new Error("Camera evidence can only be sent to a loopback API.");
      }
      if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia)
        throw new Error("Camera access needs a supported browser on localhost or HTTPS.");
      const opened = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 960 }, height: { ideal: 540 }, facingMode: "environment" },
        audio: false,
      });
      if (!alive.current || token !== generation.current) {
        opened.getTracks().forEach((track) => track.stop());
        return;
      }
      const preview = video.current;
      if (!preview) {
        opened.getTracks().forEach((track) => track.stop());
        return;
      }
      stream.current = opened;
      preview.srcObject = opened;
      await preview.play();
      if (!alive.current || token !== generation.current) return;
      background.current = null;
      previous.current = null;
      history.current = [];
      submitted.current = 0;
      setActive(true);
      setStatus("Set the empty background to enable automatic capture");
      opened.getVideoTracks().forEach((track) =>
        track.addEventListener("ended", () => {
          if (!alive.current || generation.current !== token) return;
          release();
          setActive(false);
          setStatus("Camera disconnected");
          setError("Camera access ended. Reconnect or allow access and retry.");
        }),
      );
    } catch (error) {
      if (alive.current && token === generation.current) {
        release();
        setError(cameraError(error));
        setStatus("Camera is off");
      }
    } finally {
      if (alive.current && (token === generation.current || !stream.current)) setStarting(false);
    }
  }

  function stop() {
    release();
    setActive(false);
    setStarting(false);
    setStatus("Camera is off. A submitted inspection can finish in the background.");
  }

  function sample() {
    const preview = video.current;
    if (!stream.current || !preview || preview.readyState < 2) return null;
    let canvas = sampleCanvas.current;
    if (!canvas) {
      canvas = sampleCanvas.current = document.createElement("canvas");
      canvas.width = CAMERA_WIDTH;
      canvas.height = CAMERA_HEIGHT;
    }
    const context = canvas.getContext("2d", { willReadFrequently: true });
    if (!context) return null;
    context.drawImage(preview, 0, 0, CAMERA_WIDTH, CAMERA_HEIGHT);
    return grayscale(context.getImageData(0, 0, CAMERA_WIDTH, CAMERA_HEIGHT).data);
  }

  function capture() {
    const preview = video.current;
    if (!preview?.videoWidth || !stream.current) return Promise.resolve(null);
    const canvas =
      captureCanvas.current ?? (captureCanvas.current = document.createElement("canvas"));
    const ratio = Math.min(1, 960 / Math.max(preview.videoWidth, preview.videoHeight));
    canvas.width = Math.max(1, Math.round(preview.videoWidth * ratio));
    canvas.height = Math.max(1, Math.round(preview.videoHeight * ratio));
    const context = canvas.getContext("2d");
    if (!context) return Promise.resolve(null);
    context.drawImage(preview, 0, 0, canvas.width, canvas.height);
    return new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.84));
  }

  async function inspectPending(capture: Capture) {
    if (capture.engine === "general") {
      while (alive.current) {
        const run = await api.generalSession(capture.id);
        if (run.status === "completed" || run.status === "cancelled" || run.status === "failed") {
          if (alive.current && stream.current)
            setStatus(
              `Session #${run.id} · ${run.uncertain} uncertain, ${run.unsupported} unsupported · ${run.status}`,
            );
          return;
        }
        if (stream.current) setStatus(`Queued locally · general session #${run.id}`);
        await wait();
      }
    } else {
      const run = await api.session(capture.id);
      const item = run.items.find((candidate) => !candidate.error && !candidate.result);
      const done = item ? await api.advanceSession(run.id, item.id) : run;
      if (alive.current && stream.current)
        setStatus(done.items[0]?.result?.ai_status ?? done.items[0]?.error ?? "Inspection saved");
    }
  }

  async function submit(frame: Uint8Array, manual: boolean) {
    if (
      !ready ||
      busy.current ||
      submitted.current >= CAMERA_LIMIT ||
      (engine === "specialized" && !confirmed) ||
      Date.now() - lastRequest.current < CAMERA_INTERVAL_MS
    )
      return;
    busy.current = true;
    lastRequest.current = Date.now();
    setInFlight(true);
    setError("");
    try {
      const blob = await capture();
      if (!blob || !stream.current || !alive.current) return;
      const body = new FormData();
      body.set("mode", "single");
      body.set("capture_source", "webcam");
      body.set("inspection_mode", engine);
      if (batchId !== null) body.set("batch_id", String(batchId));
      if (prompt) body.set("object_description", prompt);
      if (engine === "specialized") body.set("confirm_model_match", "true");
      body.set("files", blob, "webcam.jpg");
      setStatus(manual ? "Submitting manual still" : "Submitting suitable still");
      const run =
        engine === "general"
          ? await api.startGeneralSession(body)
          : await api.startSpecializedWebcam(body);
      submitted.current++;
      history.current = [...history.current, frame].slice(-8);
      const saved = { engine, id: run.id };
      if (alive.current) setRecent((items) => [saved, ...items].slice(0, CAMERA_LIMIT));
      await inspectPending(saved);
    } catch (error) {
      if (alive.current) {
        setError(cameraError(error));
        stop();
        await refreshPending();
      }
    } finally {
      busy.current = false;
      if (alive.current) setInFlight(false);
    }
  }

  useEffect(() => {
    if (!active) return;
    const timer = window.setInterval(() => {
      if (busy.current) return;
      if (submitted.current >= CAMERA_LIMIT) {
        stop();
        setStatus("Capture limit reached. Start a new camera session to continue.");
        return;
      }
      const frame = sample();
      if (!frame) return;
      const reason = automaticCapture(frame, previous.current, background.current, history.current);
      previous.current = frame;
      if (reason) setStatus(reason);
      else void submit(frame, false);
    }, CAMERA_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [active, batchId, confirmed, engine, prompt, ready]);

  async function resume() {
    if (!pending || busy.current) return;
    busy.current = true;
    setInFlight(true);
    setError("");
    try {
      await inspectPending(pending);
      setRecent((items) => [
        pending,
        ...items.filter((run) => run.id !== pending.id || run.engine !== pending.engine),
      ]);
      await refreshPending();
    } catch (error) {
      if (alive.current) setError(cameraError(error));
    } finally {
      busy.current = false;
      if (alive.current) setInFlight(false);
    }
  }

  return (
    <Panel title="Laptop webcam">
      <div className="space-y-3">
        <Notice>
          Preview stays on this page. Only submitted stills go to the local API. A stable foreground
          is a capture cue, not product recognition or a defect finding.
        </Notice>
        {engine === "specialized" && (
          <label className="block text-sm">
            <input
              type="checkbox"
              checked={confirmed}
              disabled={active || starting || !ready}
              onChange={(event) => setConfirmed(event.target.checked)}
            />{" "}
            I confirm this is {product ?? "the selected product"} under its trained capture
            conditions.
          </label>
        )}
        <video
          ref={video}
          muted
          playsInline
          className="max-h-80 w-full bg-background object-contain"
          aria-label="Private webcam preview"
          hidden={!active}
        />
        <p role="status">{status}</p>
        {error && (
          <p role="alert" className="text-signal">
            {error}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          {active || starting ? (
            <Button type="button" variant="outline" onClick={stop}>
              Stop camera
            </Button>
          ) : (
            <Button
              type="button"
              disabled={!ready || inFlight || (engine === "specialized" && !confirmed)}
              onClick={() => void start()}
            >
              Start camera
            </Button>
          )}
          {active && (
            <>
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  const frame = sample();
                  if (frame) {
                    background.current = frame;
                    previous.current = null;
                    setStatus("Empty background saved. Present and steady the product.");
                  }
                }}
              >
                Set empty background
              </Button>
              <Button
                type="button"
                variant="outline"
                disabled={inFlight}
                onClick={() => {
                  const frame = sample();
                  if (frame) void submit(frame, true);
                }}
              >
                Capture still
              </Button>
            </>
          )}
        </div>
        {pending && (
          <Button type="button" variant="outline" disabled={inFlight} onClick={() => void resume()}>
            Resume pending camera frame
          </Button>
        )}
        {recent.length > 0 && (
          <ul className="space-y-1 text-sm">
            {recent.map((item) => (
              <li key={item.engine + item.id}>
                {item.engine === "general" ? (
                  <Link
                    className="text-primary underline"
                    to="/inspect"
                    search={{ general: item.id }}
                  >
                    Open general session #{item.id}
                  </Link>
                ) : (
                  <Link className="text-primary underline" to="/history">
                    Open specialized history · session #{item.id}
                  </Link>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </Panel>
  );
}
