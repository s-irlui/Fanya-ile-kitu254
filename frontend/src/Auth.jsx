import { createContext, useContext, useEffect, useState, useCallback } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { api } from "./api";
const AuthContext = createContext(null);
export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    api("/api/me").then(data => setUser(data.user)).catch(err => {
      if (err.status !== 401) setError(err.message);
    }).finally(() => setLoading(false));
  }, []);
  const updateUser = useCallback(value => { setUser(value); setError(""); }, []);
  useEffect(() => {
    const expired = () => { setUser(null); setError(""); };
    window.addEventListener("fk254:session-expired", expired);
    return () => window.removeEventListener("fk254:session-expired", expired);
  }, []);
  async function logout() {
    await api("/api/auth/logout", { method: "POST", body: "{}" });
    setUser(null);
  }
  return <AuthContext.Provider value={{ user, setUser: updateUser, loading, error, logout }}>{children}</AuthContext.Provider>;
}
export const useAuth = () => useContext(AuthContext);
export function RequireAuth({ children }) {
  const { user, loading, error } = useAuth();
  const location = useLocation();
  if (loading) return <p role="status">Loading your account…</p>;
  if (error) return <p role="alert">{error} Please reload to retry.</p>;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search + location.hash }} />;
  return children;
}

export function RequireAdmin({ children }) {
  const { user } = useAuth();
  return <RequireAuth>{user?.role === "admin" ? children :
    <main className="tools-page"><header className="tools-heading"><h1>Admin access required</h1>
    <p>This account is a creator account. Platform administration is available only to an assigned administrator.</p>
    <a href="/dashboard">Go to your creator dashboard</a></header></main>}</RequireAuth>;
}
