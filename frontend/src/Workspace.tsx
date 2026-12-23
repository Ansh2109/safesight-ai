import { useState, lazy, Suspense } from "react";
import { useQuery } from "@tanstack/react-query";
import { Routes, Route, NavLink } from "react-router-dom";
import {
  Radio,
  Camera,
  LogOut,
  Menu,
  Server,
  Video,
  ScanLine,
  ClipboardList,
  ChartColumn,
} from "lucide-react";
import { api, type User } from "./services/api";
import { Brand } from "./App";
import { Monitor, CameraManager, type CameraInfo } from "./features/Cameras";
import {
  Case,
  Incidents,
  useAlerts,
  AlertStatus,
  NoticeBar,
} from "./features/Incidents";
const Zones = lazy(() =>
  import("./features/Zones").then((m) => ({ default: m.Zones })),
);
const Analytics = lazy(() => import("./features/Analytics"));
import "./workspace.css";
import "./features.css";

export default function Workspace({
  user,
  logout,
}: {
  user: User;
  logout: () => Promise<void>;
}) {
  const [mini, toggle] = useState(false),
    [selected, select] = useState(""),
    [error, warn] = useState("");
  const live = useAlerts();
  const list = useQuery({
    queryKey: ["cameras"],
    queryFn: () => api<CameraInfo[]>("/cameras"),
    refetchInterval: 1000,
    refetchIntervalInBackground: true,
  });
  const cameras = list.data ?? [],
    cam = cameras.find((c) => c.id === selected) ?? cameras[0];
  const edit = user.role !== "VIEWER";
  const run = async (path: string, data: unknown = {}, method?: string) => {
    warn("");
    try {
      await api(path, data, method);
      await list.refetch();
      return true;
    } catch (e) {
      warn((e as Error).message);
      return false;
    }
  };
  return (
    <div className={"shell " + (mini ? "compact" : "")}>
      <aside>
        <Brand />
        <small className="group">OPERATIONS</small>
        <nav>
          <NavLink end to="/" title="Live monitor">
            <Radio />
            <span>Live monitor</span>
          </NavLink>
          <NavLink to="/cameras" title="Cameras">
            <Camera />
            <span>Cameras</span>
          </NavLink>
          {edit && (
            <>
              <NavLink to="/zones" title="Safety zones">
                <ScanLine />
                <span>Safety zones</span>
              </NavLink>
              <NavLink to="/incidents" title="Incident center">
                <ClipboardList />
                <span>Incident center</span>
              </NavLink>
            </>
          )}
          <NavLink to="/analytics" title="Analytics">
            <ChartColumn />
            <span>Analytics</span>
          </NavLink>
        </nav>
        <div className="who">
          <b>{user.login[0].toUpperCase()}</b>
          <div>
            <strong>{user.login}</strong>
            <small>{user.role}</small>
          </div>
          <button
            title="Sign out"
            onClick={() => logout().catch((e) => warn(e.message))}
          >
            <LogOut />
          </button>
        </div>
      </aside>
      <main>
        <header>
          <button title="Toggle menu" onClick={() => toggle(!mini)}>
            <Menu />
          </button>
          <strong>Safety operations</strong>
          <small>Pre-event build</small>
          <span className={list.isError ? "bad" : "ok"}>
            <Server />
            {list.isError ? "Disconnected" : "Local server"}
          </span>
          <AlertStatus live={live} />
        </header>
        <div className="page">
          {(error || list.isError) && (
            <div role="alert">
              {error || "Server disconnected. Retrying…"}{" "}
              <button
                onClick={() => {
                  warn("");
                  list.refetch();
                }}
              >
                Retry
              </button>
            </div>
          )}
          <NoticeBar edit={edit} live={live} />
          <Suspense fallback={<p>Loading workspace…</p>}>
            <Routes>
              <Route
                path="/analytics"
                element={
                  <Analytics
                    cameras={cameras}
                    edit={edit}
                    admin={user.role === "ADMIN"}
                  />
                }
              />
              {edit && (
                <>
                  <Route path="/incidents" element={<Incidents />} />
                  <Route path="/incidents/:id" element={<Case />} />
                  <Route
                    path="/zones"
                    element={
                      cam ? (
                        <>
                          <div className="title">
                            <h1>Safety zones</h1>
                            <select
                              aria-label="Zone camera"
                              value={cam.id}
                              onChange={(e) => select(e.target.value)}
                            >
                              {cameras.map((c) => (
                                <option key={c.id} value={c.id}>
                                  {c.name}
                                </option>
                              ))}
                            </select>
                          </div>
                          <Zones
                            cam={cam}
                            key={cam.id}
                            admin={user.role === "ADMIN"}
                          />
                        </>
                      ) : (
                        <p>No camera selected.</p>
                      )
                    }
                  />
                </>
              )}
              <Route
                path="/cameras"
                element={
                  <CameraManager
                    cameras={cameras}
                    admin={user.role === "ADMIN"}
                    run={run}
                  />
                }
              />
              <Route
                path="*"
                element={
                  <>
                    <div className="title">
                      <div>
                        <h1>Live monitor</h1>
                        <p>Real-time camera supervision</p>
                      </div>
                      {cam && (
                        <select
                          aria-label="Camera"
                          value={cam.id}
                          onChange={(e) => select(e.target.value)}
                        >
                          {cameras.map((c) => (
                            <option value={c.id} key={c.id}>
                              {c.name}
                            </option>
                          ))}
                        </select>
                      )}
                    </div>
                    {list.isLoading ? (
                      <p>Connecting to cameras…</p>
                    ) : !cam ? (
                      <NavLink to="/cameras">
                        <Video />
                        Register a camera
                      </NavLink>
                    ) : (
                      <Monitor
                        key={cam.id}
                        cam={cam}
                        online={!list.isError}
                        edit={edit}
                        run={run}
                      />
                    )}
                  </>
                }
              />
            </Routes>
          </Suspense>
        </div>
      </main>
    </div>
  );
}
