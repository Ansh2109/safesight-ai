import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  BarChart,
  CartesianGrid,
  XAxis,
  YAxis,
  Bar,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import { FileDown, FileSpreadsheet } from "lucide-react";
import { api, base } from "../services/api";
import { when } from "./Incidents";
import type { CameraInfo } from "./Cameras";
type Summary = {
  a: number;
  b: number;
  series: { label: string; count: number }[];
  total: number;
  today: number;
  pending: number;
  active: number;
  reviewed: number;
  rejected: number;
  review_required: number;
  compliance: number | null;
  good: number;
  bad: number;
  unknown: number;
  by_category: Record<string, number>;
  by_zone: Record<string, number>;
};
export default function Analytics({
  cameras,
  edit,
  admin,
}: {
  cameras: CameraInfo[];
  edit: boolean;
  admin: boolean;
}) {
  const [days, set] = useState(7),
    [camera, select] = useState("");
  const params = new URLSearchParams({
    camera,
    days: days.toString(),
  }).toString();
  const query = useQuery({
    queryKey: ["summary", params],
    queryFn: () => api<Summary>("/analytics/overview?" + params),
    refetchInterval: 10000,
  });
  const metrics = useQuery({
    queryKey: ["metrics"],
    queryFn: () =>
      api<{
        ram_mb: number;
        available_mb: number;
        cpu_percent: number;
        gpu_percent: number | null;
      }>("/system/metrics"),
    enabled: admin,
    refetchInterval: 5000,
  });
  const s = query.data;
  return (
    <>
      <div className="title">
        <div>
          <h1>Safety analytics</h1>
          <p>
            System confirmations, including rejected cases. Select a recording
            to review playback only.
          </p>
        </div>
        <div className="actions">
          <select
            aria-label="Camera"
            value={camera}
            onChange={(e) => select(e.target.value)}
            style={{ width: "auto" }}
          >
            <option value="">All live cameras</option>
            {cameras.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
                {c.source === "file" ? " · Recording" : ""}
              </option>
            ))}
          </select>
          <select
            aria-label="Period"
            value={days}
            style={{ width: "auto" }}
            onChange={(e) => set(+e.target.value)}
          >
            <option value="1">Today</option>
            <option value="7">Last 7 days</option>
            <option value="30">Last 30 days</option>
          </select>
        </div>
      </div>
      {query.isError ? (
        <p role="alert">Analytics unavailable.</p>
      ) : !s ? (
        <p>Reading incident history…</p>
      ) : (
        <>
          <section className="tiles">
            {[
              ["Confirmed today", s.today],
              ["Active now", s.active],
              ["Awaiting review", s.pending],
              [
                "Known PPE compliance",
                s.compliance === null ? "—" : s.compliance + "%",
              ],
            ].map(([label, value]) => (
              <article key={label}>
                <div>
                  <p>{label}</p>
                  <strong>{value}</strong>
                </div>
              </article>
            ))}
          </section>
          <div className="columns">
            <article>
              <div className="bar">
                <h2>Incidents · {s.total}</h2>
                {edit && (
                  <div className="actions">
                    <a
                      className="actions"
                      href={base + "/reports/csv?" + params}
                    >
                      <FileSpreadsheet />
                      CSV
                    </a>
                    <a
                      className="actions"
                      href={base + "/reports/pdf?" + params}
                    >
                      <FileDown />
                      PDF
                    </a>
                  </div>
                )}
              </div>
              <div className="body">
                <p>
                  {when(s.a)} – {when(s.b)} IST
                </p>
                {s.total ? (
                  <ResponsiveContainer width="100%" height={255}>
                    <BarChart data={s.series}>
                      <CartesianGrid stroke="#27354a" vertical={false} />
                      <XAxis dataKey="label" stroke="#93abc6" fontSize={11} />
                      <YAxis
                        allowDecimals={false}
                        width={30}
                        stroke="#93abc6"
                      />
                      <Tooltip
                        cursor={{ fill: "#213855" }}
                        contentStyle={{
                          background: "#122239",
                          border: "1px solid #345",
                        }}
                      />
                      <Bar
                        dataKey="count"
                        name="Incidents"
                        fill="#589efe"
                        radius={[4, 4, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <p className="py-8">
                    No incidents were confirmed in this period.
                  </p>
                )}
                {Object.entries(s.by_category).map(([key, value]) => (
                  <p key={key}>
                    {key} · {value}
                  </p>
                ))}
              </div>
            </article>
            <article className="body">
              <h2>Review status</h2>
              <dl>
                <dt>Reviewed</dt>
                <dd>{s.reviewed}</dd>
                <dt>Marked false positive</dt>
                <dd>{s.rejected}</dd>
                <dt>Lost visibility cases</dt>
                <dd>{s.review_required}</dd>
              </dl>
              <h2 className="mt-6">PPE coverage</h2>
              <p>
                One sample per visible worker and required item each second.
                Unknowns are excluded from compliance.
              </p>
              <dl>
                <dt>Compliant</dt>
                <dd>{s.good}</dd>
                <dt>Violation</dt>
                <dd>{s.bad}</dd>
                <dt>Unknown</dt>
                <dd>{s.unknown}</dd>
              </dl>
            </article>
            <article className="body stack">
              <h2>Processing performance</h2>
              {cameras
                .filter((c) => (camera ? c.id === camera : c.source !== "file"))
                .map((c) => (
                  <div key={c.id}>
                    <strong>
                      {c.name} · {c.state}
                    </strong>
                    <p>
                      {c.ai?.device ?? "No device active"} ·{" "}
                      {c.ai?.analysis_fps ?? "—"} analysis fps ·{" "}
                      {c.ai?.inference_ms ?? "—"} ms · {c.ai?.skipped ?? "—"}{" "}
                      frames skipped
                    </p>
                  </div>
                ))}
              {metrics.data && (
                <small>
                  Server memory {metrics.data.ram_mb} MiB · Available RAM{" "}
                  {metrics.data.available_mb} MiB
                  {" · CPU " + metrics.data.cpu_percent + "%"}
                  {metrics.data.gpu_percent != null &&
                    " · GPU 0 " + metrics.data.gpu_percent + "%"}
                </small>
              )}
            </article>
            <article className="body stack">
              <h2>By zone</h2>
              {s.total ? (
                Object.entries(s.by_zone).map(([zone, n]) => (
                  <p key={zone}>
                    {zone} · {n}
                  </p>
                ))
              ) : (
                <p>No matching incidents.</p>
              )}
            </article>
          </div>
        </>
      )}
    </>
  );
}
