import { useState, useRef } from "react";
import {
  Maximize,
  Play,
  Square,
  VideoOff,
  Activity,
  Timer,
  Scan,
  Video,
  Download,
  Plus,
  MapPin,
  Radio,
} from "lucide-react";
import { Button } from "../components/ui/Button";
import { CameraStream } from "../components/CameraStream";
import { base } from "../services/api";
import { Recent, when } from "./Incidents";
import { ActivitySummary } from "./ActivitySummary";
type PPE = { state: string; reason: string; confidence: number };
type Analysis = {
  profile?: "manual" | "sensitive" | "balanced";
  model: string;
  state: string;
  warning?: string;
  workers?: {
    track: number;
    helmet: PPE;
    vest: PPE;
    breaches: string[];
    uncertain_zones: string[];
    zones: string[];
  }[];
  analysis_fps?: number;
  inference_ms?: number;
  device?: string;
  frame?: number;
  pending?: number;
  skipped?: number;
  processed_ms?: number;
};
export type CameraInfo = {
  ai?: Analysis;
  id: string;
  name: string;
  location: string;
  state: string;
  message: string;
  session: string | null;
  analyze?: boolean;
  capture_backend?: string;
  last_read?: number;
  viewers?: number;
  retry_in?: number;
  reconnects?: number;
  size?: number[];
  capture_fps?: number;
  age_ms?: number;
  frames?: number;
  device: number;
  width: number;
  height: number;
  fps: number;
  updated: number;
};
type Run = (path: string, data?: unknown, method?: string) => Promise<boolean>;
export function Monitor({
  cameras,
  cam,
  online,
  edit,
  run,
}: {
  cameras: CameraInfo[];
  cam: CameraInfo;
  online: boolean;
  edit: boolean;
  run: Run;
}) {
  const box = useRef<HTMLDivElement>(null),
    [busy, set] = useState(false),
    [retry, bump] = useState(0),
    [broken, fail] = useState(false);
  const path = "/cameras/" + cam.id,
    active = !!cam.session,
    fresh = online && !!cam.size && active;
  const ai = online ? cam.ai : undefined;
  const preview = active && cam.analyze === false;
  const toggle = async (analyze = true) => {
    set(true);
    fail(false);
    await run(path + (active ? "/stop" : "/start?analyze=" + analyze));
    set(false);
  };
  return (
    <>
      <section className="tiles">
        {[
          [Video, "Camera status", online ? cam.state : "Offline"],
          [
            Activity,
            "Capture rate",
            fresh && cam.capture_fps ? cam.capture_fps + " fps" : "—",
          ],
          [Scan, "Visible workers", fresh ? (ai?.workers?.length ?? "—") : "—"],
          [Timer, "Frame age", fresh ? cam.age_ms + " ms" : "—"],
        ].map(([Icon, text, value]) => {
          const Symbol = Icon as typeof Video;
          return (
            <article key={String(text)}>
              <Symbol />
              <div>
                <p>{String(text)}</p>
                <strong>{String(value)}</strong>
              </div>
            </article>
          );
        })}
      </section>
      <section className="columns">
        <article>
          <div className="bar">
            <div>
              <h2>{cam.name}</h2>
              <small>
                <MapPin />
                {cam.location}
              </small>
            </div>
            {edit && (
              <div className="actions">
                {!active && (
                  <Button
                    disabled={busy || !online}
                    variant="secondary"
                    onClick={() => toggle(false)}
                    title="Open the webcam without AI or automatic incident recording"
                  >
                    <Video />
                    Preview only
                  </Button>
                )}
                <Button
                  disabled={busy || !online}
                  variant={active ? "danger" : "primary"}
                  onClick={() => toggle()}
                >
                  {active ? (
                    <>
                      <Square />
                      {preview ? "Stop preview" : "Stop monitoring"}
                    </>
                  ) : (
                    <>
                      <Play />
                      Start monitoring
                    </>
                  )}
                </Button>
              </div>
            )}
          </div>
          <div className="screen" ref={box}>
            {fresh && !broken ? (
              <CameraStream
                key={retry}
                camera={cam.id}
                session={cam.session!}
                alt="Live webcam"
                onError={() => fail(true)}
              />
            ) : (
              <div>
                <VideoOff />
                <h2>
                  {broken
                    ? "Video interrupted"
                    : !online
                      ? "Server offline"
                      : active
                        ? cam.state
                        : "Monitoring stopped"}
                </h2>
                {broken ? (
                  <Button
                    onClick={() => {
                      fail(false);
                      bump(retry + 1);
                    }}
                  >
                    Reconnect video
                  </Button>
                ) : (
                  <p>
                    {cam.message ||
                      (active
                        ? "Waiting for a fresh frame…"
                        : edit
                          ? "Start monitoring to open the webcam."
                          : "Waiting for an operator to start the camera.")}
                  </p>
                )}
              </div>
            )}
            {fresh && !broken && (
              <span className="live">
                <Radio />
                {preview ? "Preview · AI off" : cam.state}
              </span>
            )}
          </div>
          <footer>
            <small>
              {cam.size?.join(" × ") ?? "Local capture"} · Device {cam.device}
            </small>
            {fresh && (
              <>
                {edit && (
                  <a
                    title="Download current frame"
                    href={base + path + "/snapshot"}
                  >
                    <Download />
                  </a>
                )}
                <button
                  title="Fullscreen"
                  onClick={() => box.current?.requestFullscreen()}
                >
                  <Maximize />
                </button>
              </>
            )}
          </footer>
        </article>
        <div className="stack">
          <article>
            <div className="bar">
              <h2>PPE analysis</h2>
              <strong className={ai?.state === "Running" ? "ok" : "warn"}>
                {ai?.state ?? "Idle"}
              </strong>
            </div>
            <div className="body">
              <h3>{ai?.model ?? "Helmet & vest"}</h3>
              <p>
                {preview
                  ? "Camera only"
                  : (ai?.device ??
                    (active
                      ? "Waiting for model"
                      : "Start monitoring to load the model."))}
              </p>
              {ai?.warning && <p className="warn">{ai.warning}</p>}
              <dl>
                <dt>Capture to JPEG</dt>
                <dd>
                  {ai?.processed_ms != null ? ai.processed_ms + " ms" : "—"}
                </dd>
                <dt>Skipped frames</dt>
                <dd>{ai?.skipped ?? "—"}</dd>
                {ai?.profile && (
                  <>
                    <dt>Sensitivity</dt>
                    <dd>
                      {ai.profile === "balanced"
                        ? "Balanced"
                        : ai.profile === "sensitive"
                          ? "Per item"
                          : "Single threshold"}
                    </dd>
                  </>
                )}
                <dt>Analysis rate</dt>
                <dd>{ai?.analysis_fps ? ai.analysis_fps + " fps" : "—"}</dd>
                <dt>Inference</dt>
                <dd>{ai?.inference_ms ? ai.inference_ms + " ms" : "—"}</dd>
                <dt>Pending checks</dt>
                <dd>{ai?.pending ?? "—"}</dd>
              </dl>
              {ai?.workers?.map((w) => (
                <div className="worker" key={w.track}>
                  <strong>Worker #{w.track}</strong>
                  {(["helmet", "vest"] as const).map((k) => (
                    <p
                      key={k}
                      className={
                        w[k].state === "VIOLATION"
                          ? "bad"
                          : w[k].state === "COMPLIANT"
                            ? "ok"
                            : "warn"
                      }
                    >
                      {k} · {w[k].state}{" "}
                      <small>
                        {w[k].confidence
                          ? Math.round(100 * w[k].confidence) + "%"
                          : w[k].reason}
                      </small>
                    </p>
                  ))}
                  {w.zones.length > 0 && <p>Inside · {w.zones.join(", ")}</p>}
                  {w.uncertain_zones.length > 0 && (
                    <p className="warn">
                      Location uncertain · {w.uncertain_zones.join(", ")}
                    </p>
                  )}
                  {w.breaches.map((z, i) => (
                    <p className="bad" key={i}>
                      Entry · {z}
                    </p>
                  ))}
                </div>
              ))}
            </div>
          </article>
          {edit && <Recent camera={cam.id} />}
        </div>
      </section>
      <ActivitySummary cam={cam} cameras={cameras} online={online} />
      <article className="health">
        <div className="bar">
          <h2>Camera health</h2>
        </div>
        <div className="body">
          <h3 className={fresh && !cam.message ? "ok" : ""}>
            {online ? cam.state : "Offline"}
          </h3>
          <p>
            {cam.message ||
              (!fresh ? "No live video available." : "Receiving fresh frames.")}
          </p>
          <dl>
            <dt>Target</dt>
            <dd>
              {cam.width} × {cam.height}
            </dd>
            <dt>Frame limit</dt>
            <dd>{cam.fps} fps</dd>
            <dt>Frames read</dt>
            <dd>{cam.frames ?? "—"}</dd>
            <dt>Camera driver</dt>
            <dd>{cam.capture_backend ?? "—"}</dd>
            <dt>Open streams</dt>
            <dd>{cam.viewers ?? "—"}</dd>
            <dt>Reconnects</dt>
            <dd>{cam.reconnects ?? "—"}</dd>
            {cam.retry_in != null && (
              <>
                <dt>Next attempt</dt>
                <dd>{cam.retry_in} s</dd>
              </>
            )}
          </dl>
          {cam.last_read && (
            <p className="mt-4">
              Last camera frame · {when(cam.last_read)} IST
            </p>
          )}
        </div>
      </article>
    </>
  );
}
type Draft = Pick<
  CameraInfo,
  "name" | "device" | "location" | "width" | "height" | "fps"
> &
  Partial<CameraInfo>;
export function CameraManager({
  cameras,
  admin,
  run,
}: {
  cameras: CameraInfo[];
  admin: boolean;
  run: Run;
}) {
  const [draft, change] = useState<Draft>(),
    [result, show] = useState(""),
    [busy, set] = useState(false);
  return (
    <>
      <div className="title">
        <h1>Cameras</h1>
        {admin && (
          <Button
            onClick={() =>
              change({
                name: "",
                location: "",
                device: 0,
                width: 1280,
                height: 720,
                fps: 20,
              })
            }
          >
            <Plus />
            Add camera
          </Button>
        )}
      </div>
      {draft && (
        <article className="body">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (
                await run(
                  "/cameras" + (draft.id ? "/" + draft.id : ""),
                  draft,
                  draft.id ? "PATCH" : "POST",
                )
              )
                change(undefined);
            }}
          >
            <div className="fields">
              {(
                [
                  "name",
                  "location",
                  "device",
                  "width",
                  "height",
                  "fps",
                ] as const
              ).map((k) => (
                <label key={k}>
                  {k === "device" ? "Device index" : k}
                  <input
                    type={typeof draft[k] === "string" ? "text" : "number"}
                    required
                    value={draft[k]}
                    onChange={(e) =>
                      change({
                        ...draft,
                        [k]:
                          e.target.type === "text"
                            ? e.target.value
                            : e.target.valueAsNumber,
                      })
                    }
                  />
                </label>
              ))}
            </div>
            <div className="actions">
              <Button>Save camera</Button>
              <Button
                type="button"
                variant="secondary"
                onClick={() => change(undefined)}
              >
                Cancel
              </Button>
            </div>
          </form>
        </article>
      )}
      {result && <p>{result}</p>}
      {cameras.map((c) => (
        <article key={c.id} className="bar">
          <div>
            <h2>{c.name}</h2>
            <p>
              {c.location} · Device {c.device} · {c.state}
            </p>
          </div>
          {admin && (
            <div className="actions">
              <Button
                disabled={busy}
                variant="secondary"
                onClick={async () => {
                  set(true);
                  show("Checking webcam…");
                  show(
                    (await run("/cameras/" + c.id + "/test"))
                      ? c.name + " returned a fresh frame."
                      : "Camera test failed.",
                  );
                  set(false);
                }}
              >
                Test
              </Button>
              {!c.session && (
                <>
                  <Button variant="secondary" onClick={() => change(c)}>
                    Edit
                  </Button>
                  <Button
                    variant="danger"
                    onClick={() =>
                      confirm("Archive " + c.name + "?") &&
                      run(
                        "/cameras/" + c.id + "?updated=" + c.updated,
                        undefined,
                        "DELETE",
                      )
                    }
                  >
                    Archive
                  </Button>
                </>
              )}
            </div>
          )}
        </article>
      ))}
    </>
  );
}
