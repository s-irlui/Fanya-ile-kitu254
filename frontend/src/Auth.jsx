import { createContext, useContext, useEffect, useState } from "react";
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
  async function logout() {
    await api("/api/auth/logout", { method: "POST", body: "{}" });
    setUser(null);
  }
  return <AuthContext.Provider value={{ user, setUser, loading, error, logout }}>{children}</AuthContext.Provider>;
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
