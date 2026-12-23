import { useState, useEffect, useRef } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import {
  BellRing,
  Volume2,
  VolumeX,
  ShieldCheck,
  ArrowLeft,
  TriangleAlert,
  X,
} from "lucide-react";
import { api, base } from "../services/api";
import { acceptChange } from "../services/events";
import { Button } from "../components/ui/Button";
export const when = (t: number) =>
  new Date(t * 1000).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "medium",
  });
type Notice = {
  seq: number;
  incident: string;
  action: string;
  camera: string;
  category: string;
  priority: string;
  track: number;
  zone_name: string;
  source?: string;
  media_time?: number;
  camera_name?: string;
  confirmed: number;
  created: number;
};
function recordingTime(c: Notice) {
  return c.source === "file"
    ? "Recording" +
        (c.media_time != null ? " at " + c.media_time.toFixed(1) + " s" : "") +
        " · "
    : "";
}
type Incident = Notice & {
  id: string;
  camera_name: string;
  session: string;
  frame: number;
  observed: number;
  last_observed: number | null;
  resolved: number | null;
  changed: number;
  ack_at: number | null;
  evidence_error?: string;
  integrity: string;
  context?: { zones?: { id: string; name: string }[]; floor?: number[] };
  state: string;
  reason: string;
  model: string;
  version: number;
  revision: number;
  confidence: number;
  evidence: string;
  disposition?: string;
  ack?: string;
  reviews: {
    actor: string;
    decision: string;
    notes: string;
    created: number;
  }[];
  history: { seq: number; created: number; action: string; reason?: string }[];
};
function chime(ctx: AudioContext, volume: number) {
  const osc = ctx.createOscillator(),
    gain = ctx.createGain(),
    at = ctx.currentTime;
  osc.frequency.value = 880;
  gain.gain.setValueAtTime((0.14 * volume) / 100, at);
  gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.42);
  osc.connect(gain).connect(ctx.destination);
  osc.start();
  osc.stop(at + 0.45);
}
export function useAlerts() {
  const [connected, set] = useState(false),
    [alerts, show] = useState<Notice[]>([]),
    [sound, hear] = useState(false),
    [volume, adjust] = useState(55),
    [warning, warn] = useState(""),
    [delay, measure] = useState<number>();
  const audio = useRef<AudioContext | null>(null),
    level = useRef(55),
    cache = useQueryClient();
  const toggle = async () => {
    warn("");
    if (audio.current) {
      await audio.current.close();
      audio.current = null;
      hear(false);
      return;
    }
    try {
      const ctx = new AudioContext();
      await ctx.resume();
      audio.current = ctx;
      hear(true);
      chime(ctx, level.current);
    } catch {
      warn("Sound unavailable. Check browser permissions.");
    }
  };
  useEffect(() => {
    let done = false,
      ws: WebSocket,
      timer: number,
      watch: number,
      seq = -1,
      attempts = 0;
    const refresh = () => {
      cache.invalidateQueries({ queryKey: ["incidents"] });
      cache.invalidateQueries({ queryKey: ["summary"] });
    };
    const receive = (item: Notice) => {
      const now = Date.now(),
        change = acceptChange(seq, item, now);
      if (!change || done) return;
      seq = change.next;
      refresh();
      if (["acknowledged", "RESOLVED", "CLOSED"].includes(item.action)) {
        show((list) => list.filter((old) => old.incident !== item.incident));
      }
      if (!change.notify) return;
      measure(Math.max(0, Math.round(now - item.created * 1000)));
      show((list) =>
        [item, ...list.filter((old) => old.incident !== item.incident)].slice(
          0,
          8,
        ),
      );
      if (audio.current && change.sound && item.source !== "file")
        chime(audio.current, level.current);
    };
    const open = async () => {
      if (done) return;
      if (seq >= 0) {
        try {
          const gap = await api<{ items: Notice[]; cursor: number }>(
            "/events?after=" + seq,
          );
          if (gap.cursor < seq) seq = gap.cursor;
          gap.items.forEach(receive);
        } catch {
          /* A failed REST catch-up can resume over the socket. */
        }
      }
      if (done) return;
      ws = new WebSocket(
        (location.protocol === "https:" ? "wss://" : "ws://") +
          location.host +
          base +
          "/ws/events?after=" +
          seq,
      );
      const heartbeat = () => {
        clearTimeout(watch);
        watch = window.setTimeout(() => ws.close(), 16000);
      };
      heartbeat();
      ws.onmessage = (event) => {
        if (done) return;
        heartbeat();
        const item = JSON.parse(event.data);
        if ("heartbeat" in item) return;
        if ("cursor" in item) {
          seq = item.cursor;
          set(true);
          attempts = 0;
          refresh();
          return;
        }
        receive(item);
      };
      ws.onclose = () => {
        clearTimeout(watch);
        if (done) return;
        set(false);
        timer = window.setTimeout(open, Math.min(8000, 500 * 2 ** attempts++));
      };
    };
    void open();
    return () => {
      done = true;
      clearTimeout(timer);
      clearTimeout(watch);
      ws?.close();
      audio.current?.close();
    };
  }, [cache]);
  return {
    connected,
    alert: alerts[0] as Notice | undefined,
    count: alerts.length,
    dismiss: () => show((list) => list.slice(1)),
    sound,
    toggle,
    volume,
    warning,
    delay,
    adjust: (v: number) => {
      level.current = v;
      adjust(v);
    },
  };
}
export function NoticeBar({
  live,
  edit,
}: {
  live: ReturnType<typeof useAlerts>;
  edit: boolean;
}) {
  const item = live.alert;
  if (!item) return null;
  return (
    <div className="notice" role="alert">
      <TriangleAlert />
      <div>
        <strong>
          {recordingTime(item)}
          {item.action === "reminder" ? "Reminder · " : ""}
          {item.category}
        </strong>{" "}
        · Worker #{item.track} · {item.camera_name} · {item.zone_name}
        <p>
          {item.priority} priority · {when(item.confirmed)} IST{" "}
          {live.count > 1 && " · " + (live.count - 1) + " more"}
        </p>
      </div>
      {edit && (
        <Link to={"/incidents/" + item.incident} onClick={live.dismiss}>
          Review
        </Link>
      )}
      <button title="Dismiss" onClick={live.dismiss}>
        <X />
      </button>
    </div>
  );
}
export function AlertStatus({ live }: { live: ReturnType<typeof useAlerts> }) {
  return (
    <>
      <span
        className={live.connected ? "ok" : "warn"}
        title={
          live.delay == null
            ? "Waiting for first alert"
            : "Last event to browser " + live.delay + " ms"
        }
      >
        <BellRing />
        {live.connected ? "Alerts online" : "Reconnecting"}
      </span>
      {live.sound && (
        <input
          aria-label="Alert volume"
          type="range"
          min="1"
          max="100"
          value={live.volume}
          style={{ width: 74, margin: 0 }}
          onChange={(e) => live.adjust(+e.target.value)}
        />
      )}
      <button
        onClick={live.toggle}
        aria-pressed={live.sound}
        title={live.sound ? "Mute alerts" : "Enable alert sound"}
      >
        {live.sound ? <Volume2 /> : <VolumeX />}
      </button>
      {live.warning && <small role="alert">{live.warning}</small>}
    </>
  );
}
export function Recent({ camera }: { camera: string }) {
  const feed = useQuery({
    queryKey: ["incidents", "recent", camera],
    queryFn: () => api<Incident[]>("/incidents?limit=4&camera=" + camera),
    refetchInterval: 12000,
  });
  return (
    <article>
      <div className="bar">
        <h2>Recent alerts</h2>
        <Link to="/incidents">View all</Link>
      </div>
      {feed.data?.length ? (
        feed.data.map((row) => (
          <Link className="case" key={row.id} to={"/incidents/" + row.id}>
            <TriangleAlert
              className={row.state === "ACTIVE" ? "bad" : "warn"}
            />
            <div>
              <strong>{row.category}</strong>
              <p>
                #{row.track} · {row.state.replaceAll("_", " ")}
              </p>
              <small>
                {recordingTime(row)}
                {when(row.confirmed)} IST
              </small>
            </div>
          </Link>
        ))
      ) : (
        <div className="body">
          <p>
            {feed.isError
              ? "Cannot load alerts."
              : feed.isLoading
                ? "Loading…"
                : "No incidents recorded for this camera."}
          </p>
        </div>
      )}
    </article>
  );
}

export function Incidents() {
  const [filters, set] = useState<Record<string, string>>({}),
    [page, go] = useState(0);
  const scope = useQuery({
    queryKey: ["incidents", "scopes"],
    queryFn: () =>
      api<
        {
          camera: string;
          camera_name: string;
          zone: string | null;
          zone_name: string;
        }[]
      >("/incidents/scopes"),
  });
  const cameras = new Map(scope.data?.map((c) => [c.camera, c.camera_name]));
  const zones = new Map(
    scope.data
      ?.filter(
        (c) => c.zone && (!filters.camera || c.camera === filters.camera),
      )
      .map((c) => [c.zone!, c.zone_name]),
  );
  const params = new URLSearchParams({
    ...Object.fromEntries(
      Object.entries(filters).filter(([, value]) => value !== ""),
    ),
    offset: String(page * 20),
    limit: "20",
  }).toString();
  const data = useQuery({
    queryKey: ["incidents", params],
    queryFn: () => api<Incident[]>("/incidents?" + params),
  });
  function filter(k: string, v: string) {
    go(0);
    set({ ...filters, ...(k === "camera" ? { zone: "" } : {}), [k]: v });
  }
  return (
    <>
      <div className="title">
        <div>
          <h1>Incident center</h1>
          <p>System confirmations and supervisor decisions · IST</p>
        </div>
      </div>
      <div className="fields">
        <label>
          Search
          <input
            placeholder="Camera, worker or ID"
            onChange={(e) => filter("search", e.target.value)}
          />
        </label>
        <label>
          Camera
          <select
            value={filters.camera ?? ""}
            onChange={(e) => filter("camera", e.target.value)}
          >
            <option value="">All cameras</option>
            {Array.from(cameras, ([id, name]) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Zone
          <select
            value={filters.zone ?? ""}
            onChange={(e) => filter("zone", e.target.value)}
          >
            <option value="">All zones</option>
            {Array.from(zones, ([id, name]) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </label>
        {["since", "until"].map((k) => (
          <label key={k}>
            {k === "since" ? "From (IST)" : "Through (IST)"}
            <input
              type="date"
              onChange={(e) => {
                const day = e.target.value;
                filter(
                  k,
                  day
                    ? String(
                        Date.parse(day + "T00:00:00+05:30") / 1000 +
                          (k === "until" ? 86400 : 0),
                      )
                    : "",
                );
              }}
            />
          </label>
        ))}
        {Object.entries({
          category: ["Restricted entry", "Missing helmet", "Missing vest"],
          state: ["ACTIVE", "REVIEW_REQUIRED", "RESOLVED", "CLOSED"],
          priority: ["Low", "Medium", "High", "Critical"],
          disposition: [
            "Confirmed",
            "False positive",
            "Association error",
            "Insufficient visibility",
            "Duplicate",
          ],
        }).map(([k, options]) => (
          <label key={k}>
            {k}
            <select onChange={(e) => filter(k, e.target.value)}>
              <option value="">All</option>
              {options.map((o) => (
                <option key={o} value={o}>
                  {o.replaceAll("_", " ")}
                </option>
              ))}
            </select>
          </label>
        ))}
        <label>
          Review
          <select onChange={(e) => filter("pending", e.target.value)}>
            <option value="false">All cases</option>
            <option value="true">Awaiting review</option>
          </select>
        </label>
      </div>
      {scope.isError && (
        <p role="alert">Camera and zone filters unavailable.</p>
      )}
      {filters.since && filters.until && +filters.since >= +filters.until && (
        <p role="alert">Choose an end date on or after the start.</p>
      )}
      <article>
        {data.data?.length ? (
          data.data.map((c) => (
            <Link className="case" to={"/incidents/" + c.id} key={c.id}>
              <TriangleAlert
                className={c.state === "ACTIVE" ? "bad" : "warn"}
              />
              <div>
                <strong>
                  {c.category} · #{c.track}
                </strong>
                <p>
                  {recordingTime(c)}
                  {c.camera_name} / {c.zone_name}
                </p>
                {c.evidence === "Unavailable" && (
                  <p className="bad">Snapshot unavailable</p>
                )}
              </div>
              <div>
                <strong>{c.priority}</strong>
                <p>{c.state.replaceAll("_", " ")}</p>
              </div>
              <div>
                <strong>{c.disposition ?? "Awaiting review"}</strong>
                <p>{when(c.confirmed)}</p>
              </div>
            </Link>
          ))
        ) : (
          <div className="body">
            <ShieldCheck />
            <p>
              {data.isLoading
                ? "Loading…"
                : data.isError
                  ? "Cannot load cases."
                  : "No matching incidents."}
            </p>
          </div>
        )}
      </article>
      <div className="bar">
        <Button
          variant="secondary"
          disabled={!page}
          onClick={() => go(page - 1)}
        >
          Previous
        </Button>{" "}
        Page {page + 1}
        <Button
          variant="secondary"
          disabled={data.data?.length !== 20}
          onClick={() => go(page + 1)}
        >
          Next
        </Button>
      </div>
    </>
  );
}
export function Case() {
  const { id } = useParams(),
    path = "/incidents/" + id;
  const data = useQuery({
    queryKey: ["incidents", id],
    queryFn: () => api<Incident>(path),
    refetchInterval: (query) =>
      query.state.data?.state === "ACTIVE" ? 3000 : false,
  });
  const [notes, type] = useState(""),
    [decision, choose] = useState("Confirmed"),
    [error, warn] = useState(""),
    [busy, set] = useState(false);
  const c = data.data;
  async function submit(ack: boolean) {
    set(true);
    warn("");
    try {
      await api(
        path + (ack ? "/acknowledge" : "/reviews"),
        ack ? {} : { decision, notes, version: c?.version },
      );
      if (!ack) {
        type("");
        choose("Confirmed");
      }
    } catch (e) {
      warn((e as Error).message);
    } finally {
      await data.refetch();
      set(false);
    }
  }
  if (!c) return <p>{data.isError ? "Incident unavailable." : "Loading…"}</p>;
  return (
    <>
      <Link to="/incidents" className="actions">
        <ArrowLeft />
        All incidents
      </Link>
      <div className="title">
        <div>
          <h1>
            {c.category} · Worker #{c.track}
          </h1>
          <p>
            {recordingTime(c)}
            {when(c.confirmed)} IST · {c.camera_name} ·{" "}
            {c.state.replaceAll("_", " ")}
          </p>
        </div>
        {!c.ack ? (
          <Button disabled={busy} onClick={() => submit(true)}>
            Acknowledge
          </Button>
        ) : (
          <div>
            <p>Acknowledged by {c.ack}</p>
            {c.ack_at && <small>{when(c.ack_at)} IST</small>}
          </div>
        )}
      </div>
      <div className="columns">
        <article>
          {c.evidence === "Available" ? (
            <img
              className="w-full"
              alt="Confirmation snapshot"
              src={base + path + "/evidence"}
            />
          ) : (
            <div className="body bad">
              Snapshot unavailable. {c.evidence_error}
            </div>
          )}
          <div className="body">
            <h2>{c.reason}</h2>
            <p>
              {c.model} · {Math.round(100 * c.confidence)}% detection confidence
              · Rule {c.revision} · Frame {c.frame}
            </p>
            <small>Incident {id}</small>
            <dl className="caseFacts">
              <dt>First observed</dt>
              <dd>{when(c.observed)} IST</dd>
              <dt>Confirmed</dt>
              <dd>{when(c.confirmed)} IST</dd>
              <dt>Last observed</dt>
              <dd>
                {c.last_observed
                  ? when(c.last_observed) + " IST"
                  : "Unavailable"}
              </dd>
              {c.resolved && (
                <>
                  <dt>Clearance confirmed</dt>
                  <dd>{when(c.resolved)} IST</dd>
                </>
              )}
              {c.state === "CLOSED" && (
                <>
                  <dt>Closed by operator</dt>
                  <dd>{when(c.changed)} IST</dd>
                </>
              )}
              <dt>Priority</dt>
              <dd>{c.priority}</dd>
              <dt>Snapshot integrity</dt>
              <dd>{c.integrity}</dd>
              {!!c.context?.zones?.length && (
                <>
                  <dt>Applied zones</dt>
                  <dd>{c.context.zones.map((z) => z.name).join(", ")}</dd>
                </>
              )}
              <dt>Camera session</dt>
              <dd>{c.session}</dd>
            </dl>
          </div>
        </article>
        <article className="body stack">
          <h2>Review</h2>
          <p>{c.disposition ?? "Awaiting a human decision"}</p>
          <label>
            Decision
            <select value={decision} onChange={(e) => choose(e.target.value)}>
              {[
                "Confirmed",
                "False positive",
                "Association error",
                "Insufficient visibility",
                "Duplicate",
                "Note",
                ...(c.state === "REVIEW_REQUIRED" ? ["Close"] : []),
              ].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
          <label>
            Notes
            <textarea
              rows={3}
              maxLength={1000}
              value={notes}
              onChange={(e) => type(e.target.value)}
            />
          </label>
          {error && <p role="alert">{error}</p>}
          {decision === "Close" && (
            <p>
              Closing this case records an operator decision. It does not
              confirm physical clearance.
            </p>
          )}
          {decision !== "Confirmed" && (
            <small>Add a reason in Notes before saving.</small>
          )}
          <Button
            disabled={busy || (decision !== "Confirmed" && !notes.trim())}
            onClick={() => submit(false)}
          >
            Save review
          </Button>
          {c.reviews.map((r, i) => (
            <div key={i}>
              <strong>
                {r.actor} · {r.decision}
              </strong>
              <p>{r.notes}</p>
              <small>{when(r.created)}</small>
            </div>
          ))}
          <h3>Timeline</h3>
          {c.history.map((r) => (
            <small key={r.seq}>
              {r.action.replaceAll("_", " ")} · {when(r.created)} IST{" "}
              {r.reason && " · " + r.reason}
            </small>
          ))}
        </article>
      </div>
    </>
  );
}
