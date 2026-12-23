export const base = "/api/v1";
export type User = {
  login: string;
  role: "VIEWER" | "SUPERVISOR" | "ADMIN";
  csrf: string;
};
let csrf = "";
export function identify(user: User | null) {
  csrf = user?.csrf ?? "";
}
export async function api<T>(
  path: string,
  body?: unknown,
  method = body === undefined ? "GET" : "POST",
): Promise<T> {
  const res = await fetch(base + path, {
    method,
    headers: {
      "x-safesight": "1",
      "x-csrf-token": csrf,
      ...(body === undefined
        ? {}
        : {
            "Content-Type":
              body instanceof Blob
                ? "application/octet-stream"
                : "application/json",
          }),
    },
    body: body instanceof Blob ? body : JSON.stringify(body),
  });
  if (res.status === 401 && csrf) window.dispatchEvent(new Event("expired"));
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null)
    throw Error(data?.detail ?? "Service unavailable");
  return data as T;
}
