import { lazy, Suspense, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowRight, LockKeyhole } from "lucide-react";
import { api, identify, type User } from "./services/api";
import { Button } from "./components/ui/Button";
import { Brand } from "./components/Brand";
const Workspace = lazy(() => import("./Workspace"));

const schema = z.object({
  login: z
    .string()
    .regex(/^[a-z0-9_.-]{2,48}$/i, "Use 2–48 letters, numbers or _ . -"),
  password: z.string().min(10, "Use at least 10 characters.").max(128),
});
export default function App() {
  const [user, set] = useState<User | null>(null),
    [setup, init] = useState<boolean>(),
    [error, fail] = useState("");
  const cache = useQueryClient();
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });
  useEffect(() => {
    const expire = () => {
      identify(null);
      cache.clear();
      set(null);
      init(false);
      reset();
      location.hash = "/";
    };
    window.addEventListener("expired", expire);
    api<{ setup: boolean }>("/auth/status")
      .then(async (data) => {
        if (!data.setup) {
          const u = await api<User>("/auth/me").catch(() => null);
          identify(u);
          set(u);
        }
        init(data.setup);
      })
      .catch(() => fail("Cannot reach the local server."));
    return () => window.removeEventListener("expired", expire);
  }, [cache, reset]);
  if (user)
    return (
      <Suspense
        fallback={
          <main className="login" role="status">
            Opening dashboard…
          </main>
        }
      >
        <Workspace
          user={user}
          logout={async () => {
            await api("/auth/logout", {});
            window.dispatchEvent(new Event("expired"));
          }}
        />
      </Suspense>
    );
  const submit = handleSubmit(async (input) => {
    try {
      const u = await api<User>(setup ? "/auth/setup" : "/auth/login", input);
      identify(u);
      set(u);
      reset();
      fail("");
    } catch (e) {
      fail((e as Error).message);
    }
  });
  return (
    <main className="login">
      <section>
        <Brand />
        <div className="kicker">LOCAL SAFETY MONITORING</div>
        <h1>
          {setup === undefined
            ? "Connecting"
            : setup
              ? "Create administrator"
              : "Sign in"}
        </h1>
        {setup !== undefined && (
          <form onSubmit={submit}>
            <label>
              Username
              <input autoComplete="username" {...register("login")} />
            </label>
            <label>
              Password
              <input
                type="password"
                autoComplete={setup ? "new-password" : "current-password"}
                {...register("password")}
              />
            </label>
            <p className="hint">
              {setup
                ? "Choose a password with at least 10 characters."
                : "Use your local operator account."}
            </p>
            <Button disabled={isSubmitting}>
              {setup ? "Create account" : "Sign in"} <ArrowRight />
            </Button>
          </form>
        )}
        {(error || Object.keys(errors).length > 0) && (
          <p role="alert">
            {error || errors.login?.message || errors.password?.message}
          </p>
        )}
        {setup === undefined && error && (
          <Button onClick={() => location.reload()}>Retry</Button>
        )}
        <small>
          <LockKeyhole /> Private workstation · Pre-event build
        </small>
      </section>
    </main>
  );
}
