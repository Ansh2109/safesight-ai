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
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, base } from "../services/api";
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
  mean_inference_ms?: number;
  device?: string;
  frame?: number;
  pending?: number;
  skipped?: number;
  processed_ms?: number;
};
export type CameraInfo = {
  source: "webcam" | "file" | "http" | "rtsp";
  input_key: string;
  enabled: boolean | number;
  media_time?: number | null;
  duration?: number | null;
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
  duplicates?: number;
  uptime?: number | null;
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
    [display, setDisplay] = useState<number | null>(null),
    [broken, fail] = useState(false);
  const path = "/cameras/" + cam.id,
    recording = cam.source === "file",
    active = !!cam.session,
    fresh = online && !!cam.size && active;
  const ai = active && online ? cam.ai : undefined;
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
                    disabled={busy || !online || (!active && !cam.enabled)}
                    variant="secondary"
                    onClick={() => toggle(false)}
                    title="Open this source without AI or automatic incident recording"
                  >
                    <Video />
                    Preview only
                  </Button>
                )}
                <Button
                  disabled={busy || !online || (!active && !cam.enabled)}
                  variant={active ? "danger" : "primary"}
                  onClick={() => toggle()}
                >
                  {active ? (
                    <>
                      <Square />
                      {preview
                        ? "Stop preview"
                        : recording
                          ? "Stop playback"
                          : "Stop monitoring"}
                    </>
                  ) : (
                    <>
                      <Play />
                      {recording ? "Analyze recording" : "Start monitoring"}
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
                onRate={setDisplay}
                camera={cam.id}
                session={cam.session!}
                alt={
                  recording
                    ? "Recording playback"
                    : cam.source === "webcam"
                      ? "Live webcam"
                      : "Live camera"
                }
                onError={() => fail(true)}
              />
            ) : (
              <div>
                <VideoOff />
                <h2>
                  {active && broken
                    ? "Video interrupted"
                    : !online
                      ? "Server offline"
                      : active
                        ? cam.state
                        : !cam.enabled
                          ? "Source disabled"
                          : cam.state === "Ended"
                            ? "Playback complete"
                            : cam.state === "Failed"
                              ? "Source unavailable"
                              : "Monitoring stopped"}
                </h2>
                {active && broken ? (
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
                    {!cam.enabled
                      ? "Enable this source in Cameras to use it."
                      : cam.message ||
                        (active
                          ? "Waiting for a fresh frame…"
                          : edit
                            ? recording
                              ? "Preview or analyze from the beginning."
                              : "Start monitoring to open this source."
                            : "Waiting for an operator to start the camera.")}
                  </p>
                )}
              </div>
            )}
            {fresh && !broken && (
              <span className="live">
                <Radio />
                {recording && "Recording · "}
                {preview ? "Preview · AI off" : cam.state}
              </span>
            )}
          </div>
          <footer>
            <small>
              {cam.size && cam.size.join(" × ") + " · "}
              {sourceName(cam)}
              {recording &&
                cam.media_time != null &&
                " · " +
                  cam.media_time.toFixed(1) +
                  " s / " +
                  cam.duration?.toFixed(1) +
                  " s"}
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
                      : "Start analysis to load the model."))}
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
                <dt title="Approximate changes in the image drawn in this tab, sampled over two seconds">
                  Display estimate
                </dt>
                <dd data-testid="display-rate">
                  {fresh && display != null ? display + " fps" : "—"}
                </dd>
                <dt>Inference</dt>
                <dd>{ai?.inference_ms ? ai.inference_ms + " ms" : "—"}</dd>
                <dt>Mean inference</dt>
                <dd>
                  {ai?.mean_inference_ms != null
                    ? ai.mean_inference_ms + " ms"
                    : "—"}
                </dd>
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
              (!fresh
                ? "No current frame available."
                : "Receiving fresh frames.")}
          </p>
          <dl>
            <dt>Target</dt>
            <dd>
              {cam.width} × {cam.height}
            </dd>
            <dt>Frame limit</dt>
            <dd>{cam.fps} fps</dd>
            <dt>Session uptime</dt>
            <dd>
              {cam.uptime != null
                ? Math.floor(cam.uptime / 60) + "m " + (cam.uptime % 60) + "s"
                : "—"}
            </dd>
            <dt>Frames delivered</dt>
            <dd>{cam.frames ?? "—"}</dd>
            {!recording && (
              <>
                <dt>Repeats discarded</dt>
                <dd>{cam.duplicates ?? "—"}</dd>
              </>
            )}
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
  | "name"
  | "device"
  | "location"
  | "width"
  | "height"
  | "fps"
  | "source"
  | "enabled"
  | "input_key"
> & { id?: string; updated?: number };
type Choice = { source: CameraInfo["source"]; key: string };
const sources = {
  webcam: "Local webcam / USB",
  rtsp: "RTSP · H.264",
  http: "HTTP · MJPEG",
  file: "Recording",
};
const shortKey = (key: string) =>
  key.length > 40 ? key.slice(0, 12) + "…" + key.slice(-4) : key;
function sourceName(c: CameraInfo) {
  return c.source === "webcam"
    ? "Device " + c.device
    : sources[c.source] + " · " + shortKey(c.input_key);
}
export function CameraManager({
  cameras,
  admin,
  run,
  select,
}: {
  cameras: CameraInfo[];
  admin: boolean;
  run: Run;
  select: (id: string) => void;
}) {
  const [draft, change] = useState<Draft>(),
    [file, pick] = useState<File>(),
    [result, show] = useState(""),
    [search, filter] = useState(""),
    [busy, set] = useState(false);
  const navigate = useNavigate();
  const inputs = useQuery({
    queryKey: ["inputs"],
    queryFn: () => api<Choice[]>("/inputs"),
    enabled: admin,
  });
  const choices = inputs.data?.filter((c) => c.source === draft?.source) ?? [];
  const upload = draft?.source === "file" && !draft.input_key;
  function open(d?: Draft) {
    show("");
    pick(undefined);
    change(d);
  }
  const save = async () => {
    if (!draft) return;
    set(true);
    show("");
    try {
      let input_key = draft.input_key;
      if (upload) {
        const ext = file?.name.split(".").pop()?.toLowerCase();
        if (
          !file ||
          !ext ||
          !["mp4", "mov", "avi"].includes(ext) ||
          !file.size ||
          file.size > 256 * 1024 ** 2
        )
          throw Error("Choose a non-empty MP4, MOV or AVI up to 256 MiB.");
        const data = await api<{ key: string }>(
          "/inputs/recording?extension=" + ext,
          file,
        );
        input_key = data.key;
        change({ ...draft, input_key });
        void inputs.refetch();
      }
      const {
        name,
        location,
        device,
        width,
        height,
        fps,
        enabled,
        source,
        updated,
      } = draft;
      if (
        await run(
          "/cameras" + (draft.id ? "/" + draft.id : ""),
          {
            name,
            location,
            device,
            width,
            height,
            fps,
            enabled,
            source,
            input_key,
            updated,
          },
          draft.id ? "PATCH" : "POST",
        )
      ) {
        open();
        filter("");
      }
    } catch (e) {
      show((e as Error).message);
    } finally {
      set(false);
    }
  };
  const listed = cameras.filter((c) =>
    [c.name, c.location, sourceName(c)]
      .join(" ")
      .toLowerCase()
      .includes(search.trim().toLowerCase()),
  );
  return (
    <>
      <div className="title">
        <div>
          <h1>Cameras</h1>
          <p>Live sources and local recordings</p>
        </div>
        {admin && (
          <Button
            disabled={busy || !!draft}
            onClick={() =>
              open({
                name: "",
                location: "",
                device: 0,
                width: 1280,
                height: 720,
                fps: 20,
                source: "webcam",
                input_key: "",
                enabled: true,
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
            onSubmit={(e) => {
              e.preventDefault();
              void save();
            }}
          >
            <fieldset disabled={busy} className="sourceForm">
              <legend>{draft.id ? "Edit camera" : "Register a source"}</legend>
              <div className="fields">
                <label>
                  Source type
                  <select
                    disabled={!!draft.id}
                    value={draft.source}
                    onChange={(e) => {
                      pick(undefined);
                      show("");
                      change({
                        ...draft,
                        source: e.target.value as Draft["source"],
                        input_key: "",
                      });
                    }}
                  >
                    {Object.entries(sources).map(([id, label]) => (
                      <option value={id} key={id}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
                {(
                  [
                    "name",
                    "location",
                    "device",
                    "width",
                    "height",
                    "fps",
                  ] as const
                ).map((k) =>
                  k === "device" && draft.source !== "webcam" ? null : (
                    <label key={k}>
                      {k === "device"
                        ? "Device index"
                        : k === "fps"
                          ? "Frame limit (fps)"
                          : k}
                      <input
                        type={typeof draft[k] === "string" ? "text" : "number"}
                        required
                        maxLength={k === "name" ? 60 : 80}
                        min={
                          {
                            device: 0,
                            width: 320,
                            height: 240,
                            fps: 5,
                            name: undefined,
                            location: undefined,
                          }[k]
                        }
                        max={
                          {
                            device: 15,
                            width: 1920,
                            height: 1080,
                            fps: 30,
                            name: undefined,
                            location: undefined,
                          }[k]
                        }
                        value={Number.isNaN(draft[k]) ? "" : draft[k]}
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
                  ),
                )}
              </div>
              {draft.source !== "webcam" && (
                <div className="sourceOptions">
                  {draft.source === "file" ? (
                    <p>
                      Only import authorised footage. SafeSight keeps a private
                      local copy, including after archive. Up to 30 minutes and
                      256 MiB. Playback stays separate from live totals.
                    </p>
                  ) : (
                    <p>
                      Run <strong>Add network source.cmd</strong> on this
                      computer to approve a private network{" "}
                      {draft.source === "rtsp"
                        ? "RTSP camera using H.264 over TCP"
                        : "MJPEG camera or mobile stream"}
                      . Then refresh the list.
                    </p>
                  )}
                  <div className="fields">
                    <label>
                      {draft.source === "file"
                        ? "Recording source"
                        : "Approved camera"}
                      <select
                        required={draft.source !== "file"}
                        disabled={!!draft.id}
                        value={draft.input_key}
                        onChange={(e) => {
                          pick(undefined);
                          change({ ...draft, input_key: e.target.value });
                        }}
                      >
                        <option value="">
                          {draft.source === "file"
                            ? "Import a new recording"
                            : "Select an alias"}
                        </option>
                        {draft.input_key &&
                          !choices.some((c) => c.key === draft.input_key) && (
                            <option value={draft.input_key}>
                              {shortKey(draft.input_key)}
                            </option>
                          )}
                        {choices.map((c) => (
                          <option key={c.key} value={c.key}>
                            {shortKey(c.key)}
                          </option>
                        ))}
                      </select>
                    </label>
                    {upload && (
                      <label>
                        Video file
                        <input
                          type="file"
                          required
                          accept=".mp4,.mov,.avi"
                          onChange={(e) => pick(e.target.files?.[0])}
                        />
                      </label>
                    )}
                    {!draft.id && (
                      <Button
                        type="button"
                        variant="secondary"
                        disabled={inputs.isFetching}
                        onClick={() => void inputs.refetch()}
                      >
                        Refresh list
                      </Button>
                    )}
                  </div>
                  {inputs.isError && (
                    <p className="warn" role="alert">
                      {inputs.error.message}
                    </p>
                  )}
                </div>
              )}
              <label className="enabled">
                <input
                  type="checkbox"
                  checked={!!draft.enabled}
                  onChange={(e) =>
                    change({ ...draft, enabled: e.target.checked })
                  }
                />
                Enabled
              </label>
              <div className="actions">
                <Button>
                  {busy
                    ? upload
                      ? "Validating recording…"
                      : "Saving…"
                    : "Save camera"}
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => open()}
                >
                  Cancel
                </Button>
              </div>
            </fieldset>
          </form>
        </article>
      )}
      {result && <p role="status">{result}</p>}
      <input
        aria-label="Search sources"
        placeholder="Search by camera, location or source"
        type="search"
        value={search}
        onChange={(e) => filter(e.target.value)}
      />
      {listed.length === 0 && <p>No matching sources.</p>}
      {listed.map((c) => (
        <article key={c.id} className="bar">
          <div>
            <h2>{c.name}</h2>
            <p>
              {c.location} · {sourceName(c)} ·{" "}
              {c.enabled ? c.state : "Disabled"}
            </p>
          </div>
          <div className="actions">
            <Button
              variant="secondary"
              disabled={busy || !!draft}
              onClick={() => {
                select(c.id);
                navigate("/");
              }}
            >
              Open monitor
            </Button>
            {admin && (
              <>
                <Button
                  disabled={busy || !c.enabled || !!draft}
                  variant="secondary"
                  onClick={async () => {
                    set(true);
                    show("Checking input…");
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
                    <Button
                      disabled={busy || !!draft}
                      variant="secondary"
                      onClick={() => open(c)}
                    >
                      Edit
                    </Button>
                    <Button
                      disabled={busy || !!draft}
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
              </>
            )}
          </div>
        </article>
      ))}
    </>
  );
}
