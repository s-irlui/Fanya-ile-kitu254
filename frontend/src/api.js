import { useCallback, useEffect, useState } from "react";

export async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, { credentials: "same-origin", cache: "no-store", ...options,
      headers: { "Content-Type": "application/json", ...options.headers } });
  } catch (cause) {
    if (cause.name === "AbortError") throw cause;
    throw new Error("Couldn't reach the server. Check your connection and try again.", { cause });
  }
  let result;
  try { result = await response.json(); }
  catch { result = { error: "The server returned an unexpected response. Please try again." }; }
  if (!response.ok) {
    const error = new Error(result.error || "Request failed.");
    error.status = response.status;
    if (response.status === 401 && !path.startsWith("/api/auth/")) {
      window.dispatchEvent(new Event("fk254:session-expired"));
    }
    throw error;
  }
  return result;
}

// Visible tabs refresh sequentially. Keep confirmed data on transient failures,
// back off retries, and cancel old requests when navigating between creators.
export function useRemote(path, refreshInterval = 0) {
  const [snapshot, setSnapshot] = useState({ path, data: null, loading: true, error: "", refreshError: "", updatedAt: null });
  const [version, setVersion] = useState(0);
  const reload = useCallback(() => setVersion(value => value + 1), []);
  useEffect(() => {
    let active = true;
    let inFlight = false;
    let failures = 0;
    let timer;
    let controller;
    setSnapshot(previous => previous.path === path
      ? { ...previous, loading: !previous.data, error: "" }
      : { path, data: null, loading: true, error: "", refreshError: "", updatedAt: null });
    async function refresh() {
      if (!active || inFlight) return;
      inFlight = true;
      controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 20000);
      try {
        const data = await api(path, { signal: controller.signal });
        if (active) {
          failures = 0;
          setSnapshot({ path, data, loading: false, error: "", refreshError: "", updatedAt: Date.now() });
        }
      } catch (error) {
        if (active) {
          failures += 1;
          const message = error.name === "AbortError" ? "The connection timed out. Retrying…" : error.message;
          setSnapshot(previous => {
            const data = previous.path === path ? previous.data : null;
            return { ...previous, path, data, loading: false,
              error: data ? "" : message, refreshError: data ? message : "" };
          });
        }
      } finally {
        clearTimeout(timeout);
        inFlight = false;
        if (active && refreshInterval > 0 && !document.hidden) {
          timer = setTimeout(refresh, Math.min(60000, refreshInterval * 2 ** Math.min(failures, 4)));
        }
      }
    }
    function resume() {
      clearTimeout(timer);
      if (!document.hidden) refresh();
    }
    function visibility() {
      clearTimeout(timer);
      if (!document.hidden) refresh();
    }
    refresh();
    if (refreshInterval > 0) {
      document.addEventListener("visibilitychange", visibility);
      window.addEventListener("focus", resume);
      window.addEventListener("online", resume);
    }
    return () => {
      active = false;
      clearTimeout(timer);
      controller?.abort();
      document.removeEventListener("visibilitychange", visibility);
      window.removeEventListener("focus", resume);
      window.removeEventListener("online", resume);
    };
  }, [path, version, refreshInterval]);
  return { ...(snapshot.path === path ? snapshot
    : { data: null, loading: true, error: "", refreshError: "", updatedAt: null }), reload };
}
export const money = value => "KES " + Number(value || 0).toLocaleString("en-KE");
export const initials = value => (value || "").split(" ").map(v => v[0]).slice(0, 2).join("").toUpperCase();
export const creatorView = c => ({ ...c, name: c.displayName, initials: initials(c.displayName),
  supporters: c.stats?.count || 0, support: money(c.stats?.total) });

// getRandomValues remains available on local HTTP Wi-Fi addresses where
// crypto.randomUUID is restricted to secure contexts.
export function requestId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = [...bytes].map(value => value.toString(16).padStart(2, "0")).join("");
  return hex.slice(0,8)+"-"+hex.slice(8,12)+"-"+hex.slice(12,16)+"-"+hex.slice(16,20)+"-"+hex.slice(20);
}
export function useProfileLink(username) {
  const { data, error } = useRemote("/api/config");
  return { link: data ? (data.shareOrigin || location.origin) + "/u/" + encodeURIComponent(username) : "",
    error };
}
