import { useQuery } from "@tanstack/react-query";
import { api } from "../services/api";
import type { CameraInfo } from "./Cameras";
import { when } from "./Incidents";
type Totals = {
  b: number;
  today: number;
  active: number;
  pending: number;
  review_required: number;
  compliance: number | null;
  good: number;
  bad: number;
  unknown: number;
  series: { count: number; label: string }[];
};
export function ActivitySummary({
  cam,
  cameras,
  online,
}: {
  cam: CameraInfo;
  cameras: CameraInfo[];
  online: boolean;
}) {
  const q = useQuery({
    queryKey: ["summary", "today", cam.id],
    queryFn: () => api<Totals>("/analytics/overview?days=1&camera=" + cam.id),
    refetchInterval: 5000,
  });
  const s = q.data;
  const peak = Math.max(1, ...(s?.series.map((row) => row.count) ?? []));
  const devices = cameras.filter((c) => c.source !== "file" && c.enabled);
  const connected = devices.filter(
    (c) => c.session && c.size && c.state !== "Stale",
  ).length;
  return (
    <article className="daily">
      <div className="bar">
        <h2>{cam.source === "file" ? "Playback summary" : "Shift overview"}</h2>
        <small>{cam.name} · Today in IST</small>
      </div>
      {!online || q.isError ? (
        <p className="body warn">
          Totals unavailable. {s && "Last update " + when(s.b) + " IST"}
        </p>
      ) : !s ? (
        <p className="body">Loading activity…</p>
      ) : (
        <>
          <div className="dailyMetrics">
            <div>
              <small>Live sources online</small>
              <strong>
                {connected} / {devices.length}
              </strong>
            </div>
            <div>
              <small>Active now</small>
              <strong className={s.active ? "bad" : ""}>{s.active}</strong>
            </div>
            <div>
              <small>Confirmed today</small>
              <strong>{s.today}</strong>
            </div>
            <div>
              <small>Unreviewed today</small>
              <strong>{s.pending}</strong>
            </div>
            <div>
              <small>Visibility lost today</small>
              <strong>{s.review_required}</strong>
            </div>
            <div>
              <small>Known compliance</small>
              <strong>
                {s.compliance === null ? "—" : s.compliance + "%"}
              </strong>
            </div>
            <div>
              <small>Unknown items</small>
              <strong>{s.unknown}</strong>
            </div>
          </div>
          <div className="body">
            <p>Hourly confirmations · Includes rejected cases</p>
            {s.today > 0 ? (
              <>
                <div
                  className="hours"
                  role="img"
                  aria-label={s.series
                    .map((r) => r.label + " " + r.count)
                    .join(", ")}
                >
                  {s.series.map((r) => (
                    <i
                      key={r.label}
                      style={{
                        height: r.count
                          ? Math.max(4, (100 * r.count) / peak) + "%"
                          : 0,
                      }}
                      title={r.label + " · " + r.count}
                    />
                  ))}
                </div>
                <div className="hourLabels">
                  <span>00:00</span>
                  <span>{s.series.at(-1)?.label}</span>
                </div>
              </>
            ) : (
              <p>No confirmations today for this source.</p>
            )}
            <small>
              {s.good + s.bad} known PPE samples · {s.unknown} uncertain ·
              Updated {when(s.b)} IST
            </small>
          </div>
        </>
      )}
    </article>
  );
}
