import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Stage, Layer, Circle, Line } from "react-konva";
import { Link, useBlocker } from "react-router-dom";
import { Undo2, Plus, Maximize, Minimize } from "lucide-react";
import { api } from "../services/api";
import { CameraStream } from "../components/CameraStream";
import { Button } from "../components/ui/Button";
import type { CameraInfo } from "./Cameras";
type Point = [number, number];
type Zone = {
  id?: string;
  name: string;
  color: string;
  points: Point[];
  aspect?: number;
  enabled: boolean;
  restricted: boolean;
  required: string[] | null;
  priority: number;
  revision: number;
  camera: string;
};
type Policy = {
  profile?: "manual" | "sensitive" | "balanced";
  confirm: number;
  clear: number;
  grace: number;
  cooldown: number;
  confidence: number;
  required: string[];
};
type Settings = { revision: number; policy: Policy; zones: Zone[] };
function PPE({ items, set }: { items: string[]; set: (v: string[]) => void }) {
  return (
    <div className="actions">
      {["helmet", "vest"].map((item) => (
        <label key={item}>
          <input
            type="checkbox"
            checked={items.includes(item)}
            onChange={(e) =>
              set(
                e.target.checked
                  ? [...items, item]
                  : items.filter((k) => k !== item),
              )
            }
          />{" "}
          Require {item}
        </label>
      ))}
    </div>
  );
}
const clamp = (v: number) => Math.max(0, Math.min(1, v));
export function Zones({
  cam,
  admin,
  cameras,
  select,
}: {
  cam: CameraInfo;
  admin: boolean;
  cameras: CameraInfo[];
  select: (id: string) => void;
}) {
  const ref = useRef<HTMLDivElement>(null),
    [width, resize] = useState(1);
  const panel = useRef<HTMLElement>(null);
  const [wide, expand] = useState(false);
  const settings = useQuery({
    queryKey: ["settings", cam.id],
    queryFn: () => api<Settings>("/settings?camera=" + cam.id),
  });
  const [edit, set] = useState<Zone>(),
    [policy, change] = useState<Policy>(),
    [error, warn] = useState("");
  const ruleRevision = useRef(0);
  const updateRule = (next: Policy) => {
    if (!policy) ruleRevision.current = settings.data!.revision;
    change(next);
  };
  useBlocker(
    () =>
      !!(edit || policy) && !confirm("Discard unsaved zone or rule changes?"),
  );
  const [undo, keep] = useState<Point[][]>([]),
    [busy, wait] = useState(false);
  const aspect = cam.size ? cam.size[0] / cam.size[1] : cam.width / cam.height;
  const h = width / aspect;
  useEffect(() => {
    const observer = new ResizeObserver(([e]) => resize(e.contentRect.width));
    observer.observe(ref.current!);
    function fullscreen() {
      expand(document.fullscreenElement === panel.current);
    }
    document.addEventListener("fullscreenchange", fullscreen);
    return () => {
      observer.disconnect();
      document.removeEventListener("fullscreenchange", fullscreen);
    };
  }, []);
  useEffect(() => {
    function prompt(e: BeforeUnloadEvent) {
      if (edit || policy) e.preventDefault();
    }
    window.addEventListener("beforeunload", prompt);
    return () => window.removeEventListener("beforeunload", prompt);
  }, [edit, policy]);
  const s = settings.data,
    rule = policy ?? s?.policy;
  const patch = (args: Partial<Zone>) => {
    if (edit) {
      if (args.points) keep([...undo.slice(-30), edit.points]);
      set({ ...edit, ...args });
    }
  };
  const points = edit?.points ?? [];
  function replace(i: number, p: Point) {
    patch({ points: points.map((v, j) => (i === j ? p : v)) });
  }
  async function save(path: string, body: unknown, method: string) {
    wait(true);
    warn("");
    try {
      await api(path, body, method);
      await settings.refetch();
      set(undefined);
      change(undefined);
      keep([]);
    } catch (e) {
      warn((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <div className="title">
        <h1>Safety zones</h1>
        <select
          aria-label="Zone camera"
          value={cam.id}
          onChange={(e) => {
            if (
              !(edit || policy) ||
              confirm("Discard unsaved edits and switch camera?")
            )
              select(e.target.value);
          }}
        >
          {cameras.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </div>
      <div className="columns">
        <article ref={panel} className="zonePanel">
          <div className="bar">
            <h2>{edit ? "Edit boundary" : "Camera view"}</h2>
            <small>
              {cam.name}
              {cam.source === "file" ? " · Recording" : ""}
            </small>
            {document.fullscreenEnabled && (
              <button
                className="actions"
                onClick={async () => {
                  try {
                    if (wide) await document.exitFullscreen();
                    else await panel.current?.requestFullscreen();
                  } catch {
                    warn("Full screen is unavailable in this browser.");
                  }
                }}
              >
                {wide ? <Minimize /> : <Maximize />}
                {wide ? "Exit full screen" : "Full screen"}
              </button>
            )}
          </div>
          <div
            className="zoneView"
            ref={ref}
            style={{
              height: h,
              maxWidth: wide
                ? "calc((100dvh - 88px) * " + aspect + ")"
                : undefined,
            }}
          >
            {cam.size && cam.session ? (
              <CameraStream
                camera={cam.id}
                session={cam.session}
                alt="Zone preview"
                preview
              />
            ) : (
              <p>Start preview or analysis to see the source.</p>
            )}
            <Stage
              width={width}
              height={h}
              onPointerDown={(e) => {
                if (
                  !edit ||
                  points.length >= 32 ||
                  e.target !== e.target.getStage()
                )
                  return;
                const p = e.target.getStage()?.getPointerPosition();
                if (p)
                  patch({
                    points: [...points, [clamp(p.x / width), clamp(p.y / h)]],
                  });
              }}
            >
              <Layer>
                {(edit ? [edit] : (s?.zones ?? [])).map((z) => (
                  <Line
                    key={z.id ?? "draft"}
                    points={z.points.flatMap(([x, y]) => [x * width, y * h])}
                    closed={z.points.length > 2}
                    fill={z.color + "26"}
                    stroke={z.color}
                    strokeWidth={2}
                    dash={z.enabled ? [] : [6, 5]}
                    listening={false}
                  />
                ))}
                {points.map(([x, y], i) => (
                  <Circle
                    key={i}
                    x={x * width}
                    y={y * h}
                    radius={6}
                    fill="#fff"
                    stroke="#1367c9"
                    strokeWidth={2}
                    draggable
                    onDragEnd={(e) =>
                      replace(i, [
                        clamp(e.target.x() / width),
                        clamp(e.target.y() / h),
                      ])
                    }
                  />
                ))}
              </Layer>
            </Stage>
          </div>
          <div className="body stack">
            {edit ? (
              <>
                <p>
                  Click to add corners and drag to adjust. The last point
                  connects to the first. Use the floor area where workers stand.{" "}
                  {points.length} / 32 corners. Check the view again if the
                  camera moves.
                </p>
                <div className="actions">
                  <Button
                    variant="secondary"
                    disabled={!undo.length}
                    onClick={() => {
                      set({ ...edit, points: undo.at(-1)! });
                      keep(undo.slice(0, -1));
                    }}
                  >
                    <Undo2 />
                    Undo
                  </Button>
                  <Button
                    variant="secondary"
                    disabled={points.length >= 32}
                    onClick={() => patch({ points: [...points, [0.5, 0.5]] })}
                  >
                    Add coordinate
                  </Button>
                </div>
                {points.map(([x, y], i) => (
                  <div key={i} className="coordinates">
                    <span>{i + 1}</span>
                    {[x, y].map((v, j) => (
                      <input
                        key={j}
                        aria-label={"Point " + (i + 1) + " " + (j ? "Y" : "X")}
                        type="number"
                        min="0"
                        max="1"
                        step=".001"
                        value={+v.toFixed(4)}
                        onChange={(e) => {
                          const n = clamp(+e.target.value);
                          replace(i, j ? [x, n] : [n, y]);
                        }}
                      />
                    ))}
                    <button
                      disabled={points.length < 2 || points.length >= 32}
                      onClick={() => {
                        const [a, b] = points[(i + 1) % points.length];
                        patch({
                          points: [
                            ...points.slice(0, i + 1),
                            [(a + x) / 2, (b + y) / 2],
                            ...points.slice(i + 1),
                          ],
                        });
                      }}
                    >
                      Insert
                    </button>
                    <button
                      onClick={() =>
                        patch({ points: points.filter((_, j) => i !== j) })
                      }
                    >
                      Remove
                    </button>
                  </div>
                ))}
              </>
            ) : (
              <p>
                Draw around a restricted floor area. A worker’s lower box edge
                estimates foot position. Hidden feet leave entry uncertain.{" "}
                <Link to="/">Live monitor</Link>
              </p>
            )}
          </div>
        </article>
        <article className="body stack">
          {(settings.isError || error) && (
            <p role="alert">{error || "Could not load zone rules."}</p>
          )}
          {s &&
            (!edit ? (
              <>
                <h2>Safety zones</h2>
                {!s.zones.length && <p>No zones on this camera.</p>}
                {s.zones.map((z) => (
                  <button
                    className="case"
                    disabled={!!policy}
                    key={z.id}
                    onClick={() => set({ ...z, revision: s.revision })}
                  >
                    <span style={{ color: z.color }}>◆</span>
                    {z.name} ·{" "}
                    {cam.size &&
                    z.aspect &&
                    Math.abs(aspect / z.aspect - 1) >= 0.005
                      ? "Check alignment · "
                      : ""}
                    {z.enabled
                      ? z.restricted
                        ? "Restricted"
                        : "PPE only"
                      : "Off"}
                  </button>
                ))}
                <Button
                  disabled={!!policy || !cam.size}
                  onClick={() =>
                    set({
                      name: "",
                      points: [],
                      camera: cam.id,
                      enabled: true,
                      restricted: true,
                      color: "#f6a13e",
                      priority: 2,
                      revision: s.revision,
                      required: null,
                    })
                  }
                >
                  <Plus />
                  New zone
                </Button>
                {!cam.size && (
                  <small>Start the camera to draw a new zone.</small>
                )}
                {admin && rule && (
                  <>
                    <hr />
                    <h2>Camera rules</h2>
                    <PPE
                      items={rule.required}
                      set={(v) => updateRule({ ...rule, required: v })}
                    />
                    <label>
                      Detection sensitivity
                      <select
                        value={rule.profile ?? "manual"}
                        onChange={(e) =>
                          updateRule({
                            ...rule,
                            profile: e.target.value as Policy["profile"],
                          })
                        }
                      >
                        <option value="balanced">
                          Balanced · combined helmets
                        </option>
                        <option value="manual">
                          Single confidence threshold
                        </option>
                        <option value="sensitive">
                          More sensitive · per item
                        </option>
                      </select>
                    </label>
                    {rule.profile === "balanced" && (
                      <small>
                        Combined helmet models · Helmet 30% · Missing helmet 25%
                        · Vest 20% · Missing vest 20%. Check each alert. Lower
                        thresholds can flag more false positives.
                      </small>
                    )}
                    {rule.profile === "sensitive" && (
                      <small>
                        Helmet 45% · Missing helmet 35% · Vest 25% · Missing
                        vest 30%. Lower thresholds can increase false alerts.
                        Check each incident.
                      </small>
                    )}
                    {(["confidence", "confirm", "clear", "grace"] as const).map(
                      (k, i) =>
                        k === "confidence" &&
                        rule.profile !== "manual" ? null : (
                          <label key={k}>
                            {
                              [
                                "PPE confidence (0.2–0.95)",
                                "Confirmation (seconds)",
                                "Clearance (seconds)",
                                "Visibility grace (seconds)",
                              ][i]
                            }
                            <input
                              type="number"
                              step=".05"
                              value={rule[k]}
                              onChange={(e) =>
                                updateRule({
                                  ...rule,
                                  [k]: Number(e.target.value),
                                })
                              }
                            />
                          </label>
                        ),
                    )}
                    <label>
                      Reminder interval (seconds)
                      <input
                        type="number"
                        min="0"
                        max="3600"
                        step="1"
                        value={rule.cooldown}
                        onChange={(e) =>
                          updateRule({
                            ...rule,
                            cooldown: Number(e.target.value),
                          })
                        }
                      />
                    </label>
                    <small>
                      Use 0 for no repeats or 5–3600 seconds for reminders.
                      Acknowledging the incident stops reminders. New incidents
                      always alert immediately.
                    </small>
                    {policy && (
                      <div className="actions">
                        <Button
                          disabled={busy}
                          onClick={() =>
                            save(
                              "/settings?camera=" +
                                cam.id +
                                "&rev=" +
                                ruleRevision.current,
                              policy,
                              "PATCH",
                            )
                          }
                        >
                          Apply rules
                        </Button>
                        <Button
                          variant="secondary"
                          onClick={() => change(undefined)}
                        >
                          Discard
                        </Button>
                      </div>
                    )}
                  </>
                )}
              </>
            ) : (
              <>
                <label>
                  Zone name
                  <input
                    value={edit.name}
                    onChange={(e) => patch({ name: e.target.value })}
                  />
                </label>
                <div className="actions">
                  <input
                    type="color"
                    aria-label="Color"
                    value={edit.color}
                    onChange={(e) => patch({ color: e.target.value })}
                  />
                  <label>
                    <input
                      type="checkbox"
                      checked={edit.enabled}
                      onChange={(e) => patch({ enabled: e.target.checked })}
                    />{" "}
                    Enabled
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      checked={edit.restricted}
                      onChange={(e) => patch({ restricted: e.target.checked })}
                    />{" "}
                    Restricted
                  </label>
                </div>
                <label>
                  Priority
                  <select
                    value={edit.priority}
                    onChange={(e) => patch({ priority: +e.target.value })}
                  >
                    {["Low", "Medium", "High", "Critical"].map((v, i) => (
                      <option value={i} key={v}>
                        {v}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={edit.required === null}
                    onChange={(e) =>
                      patch({
                        required: e.target.checked ? null : s.policy.required,
                      })
                    }
                  />{" "}
                  Use camera PPE rules
                </label>
                {edit.required && (
                  <PPE
                    items={edit.required}
                    set={(v) => patch({ required: v })}
                  />
                )}
                <Button
                  disabled={busy || !edit.name.trim() || points.length < 3}
                  onClick={() => {
                    const body = {
                      ...edit,
                      aspect: cam.size ? aspect : edit.aspect,
                    };
                    delete body.id;
                    save(
                      "/zones" + (edit.id ? "/" + edit.id : ""),
                      body,
                      edit.id ? "PATCH" : "POST",
                    );
                  }}
                >
                  Save zone
                </Button>
                <div className="actions">
                  <Button
                    variant="secondary"
                    onClick={() => {
                      set(undefined);
                      keep([]);
                      warn("");
                    }}
                  >
                    Discard
                  </Button>
                  {edit.id && (
                    <Button
                      variant="danger"
                      disabled={busy}
                      onClick={() =>
                        confirm("Delete this zone?") &&
                        save(
                          "/zones/" + edit.id + "?rev=" + edit.revision,
                          undefined,
                          "DELETE",
                        )
                      }
                    >
                      Delete
                    </Button>
                  )}
                </div>
              </>
            ))}
        </article>
      </div>
    </>
  );
}
