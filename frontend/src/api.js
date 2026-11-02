import { useCallback, useEffect, useState } from "react";
export async function api(path, options = {}) {
  const response = await fetch(path, { credentials: "same-origin", ...options,
    headers: { "Content-Type": "application/json", ...options.headers } });
  const result = await response.json();
  if (!response.ok) {
    const error = new Error(result.error || "Request failed.");
    error.status = response.status;
    throw error;
  }
  return result;
}
export function useRemote(path) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [version, setVersion] = useState(0);
  const reload = useCallback(() => setVersion(v => v + 1), []);
  useEffect(() => {
    let active = true;
    setLoading(true); setError("");
    api(path).then(value => { if (active) setData(value); })
      .catch(err => { if (active) setError(err.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [path, version]);
  return { data, error, loading, reload };
}
export const money = value => "KES " + Number(value || 0).toLocaleString("en-KE");
export const initials = value => (value || "").split(" ").map(v => v[0]).slice(0, 2).join("").toUpperCase();
export const creatorView = c => ({ ...c, name: c.displayName, initials: initials(c.displayName),
  supporters: c.stats?.count || 0, support: money(c.stats?.total) });
