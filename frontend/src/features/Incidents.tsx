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
  confirmed: number;
  created: number;
};
type Incident = Notice & {
  id: string;
  camera_name: string;
  session: string;
  frame: number;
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
  history: Notice[];
};
export function useAlerts() {
  const [connected, set] = useState(false),
    [alert, show] = useState<Notice>(),
    [sound, hear] = useState(false);
  const seq = useRef(-1),
    audio = useRef<AudioContext | null>(null),
    cache = useQueryClient();
  const toggle = async () => {
    if (audio.current) {
      await audio.current.close();
      audio.current = null;
      hear(false);
    } else {
      audio.current = new AudioContext();
      await audio.current.resume();
      hear(true);
    }
  };
  useEffect(() => {
    let done = false,
      ws: WebSocket,
      timer: number;
    const refresh = () => {
      cache.invalidateQueries({ queryKey: ["incidents"] });
      cache.invalidateQueries({ queryKey: ["summary"] });
    };
    const open = () => {
      ws = new WebSocket(
        "ws://" + location.host + base + "/ws/events?after=" + seq.current,
      );
      ws.onmessage = (event) => {
        const item = JSON.parse(event.data);
        const change = acceptChange(seq.current, item, Date.now());
        if (!change) return;
        seq.current = change.next;
        if ("cursor" in item) set(true);
        refresh();
        if (!change.notify) return;
        show(item);
        const a = audio.current;
        if (a && change.sound) {
          const o = a.createOscillator(),
            g = a.createGain();
          o.frequency.value = 680;
          g.gain.setValueAtTime(0.09, a.currentTime);
          g.gain.exponentialRampToValueAtTime(0.001, a.currentTime + 0.4);
          o.connect(g).connect(a.destination);
          o.start();
          o.stop(a.currentTime + 0.42);
        }
      };
      ws.onclose = () => {
        set(false);
        if (!done) timer = window.setTimeout(open, 1800);
      };
    };
    open();
    return () => {
      done = true;
      clearTimeout(timer);
      ws.close();
      audio.current?.close();
    };
  }, [cache]);
  return { connected, alert, dismiss: () => show(undefined), sound, toggle };
}
export function NoticeBar({
  live,
  edit,
}: {
  live: ReturnType<typeof useAlerts>;
  edit: boolean;
}) {
  return (
    <>
      {live.alert && (
        <div className="notice">
          <TriangleAlert />
          <div>
            <strong>{live.alert.category}</strong> · Worker #{live.alert.track}{" "}
            · {live.alert.zone_name} · {when(live.alert.confirmed)} IST
          </div>
          {edit && (
            <Link
              to={"/incidents/" + live.alert.incident}
              onClick={live.dismiss}
            >
              Review
            </Link>
          )}
          <button title="Dismiss" onClick={live.dismiss}>
            <X />
          </button>
        </div>
      )}
    </>
  );
}
export function AlertStatus({ live }: { live: ReturnType<typeof useAlerts> }) {
  return (
    <>
      <span className={live.connected ? "ok" : "warn"}>
        <BellRing />
        {live.connected ? "Alerts online" : "Reconnecting"}
      </span>
      <button
        onClick={live.toggle}
        title={live.sound ? "Mute alerts" : "Enable alert sound"}
      >
        {live.sound ? <Volume2 /> : <VolumeX />}
      </button>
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
              <small>{when(row.confirmed)} IST</small>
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
  const params = new URLSearchParams({
    ...filters,
    offset: String(page * 20),
    limit: "20",
  }).toString();
  const data = useQuery({
    queryKey: ["incidents", params],
    queryFn: () => api<Incident[]>("/incidents?" + params),
  });
  function filter(k: string, v: string) {
    go(0);
    set({ ...filters, [k]: v });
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
        {Object.entries({
          category: ["Restricted entry", "Missing helmet", "Missing vest"],
          state: ["ACTIVE", "REVIEW_REQUIRED", "RESOLVED", "CLOSED"],
          priority: ["Medium", "High", "Critical"],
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
                  {c.camera_name} / {c.zone_name}
                </p>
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
            {when(c.confirmed)} IST · {c.camera_name} ·{" "}
            {c.state.replaceAll("_", " ")}
          </p>
        </div>
        {!c.ack ? (
          <Button disabled={busy} onClick={() => submit(true)}>
            Acknowledge
          </Button>
        ) : (
          <p>Acknowledged by {c.ack}</p>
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
            <div className="body bad">Snapshot unavailable</div>
          )}
          <div className="body">
            <h2>{c.reason}</h2>
            <p>
              {c.model} · {Math.round(100 * c.confidence)}% detection confidence
              · Rule {c.revision} · Frame {c.frame}
            </p>
            <small>Incident {id}</small>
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
          <Button disabled={busy} onClick={() => submit(false)}>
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
              {r.action} · {when(r.created)}
            </small>
          ))}
        </article>
      </div>
    </>
  );
}
