import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
export default function ResetPassword() {
  const [token] = useState(() => location.hash.slice(1));
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  async function submit(event) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    if (form.password !== form.confirm) return setMessage("Passwords do not match.");
    setBusy(true); setMessage("");
    try {
      await api("/api/auth/reset-password", { method: "POST", body: JSON.stringify({ token, password: form.password }) });
      setDone(true);
      history.replaceState(null, "", location.pathname);
    } catch (err) { setMessage(err.message); } finally { setBusy(false); }
  }
  return <main className="forgot-page"><section className="forgot-card"><h1>Reset your password</h1>
    {done ? <p>Your password has been changed. <Link to="/login">Sign in</Link></p> :
    <form className="forgot-form" onSubmit={submit}>
      <label>New password<input name="password" type="password" minLength={8} required autoComplete="new-password" /></label>
      <label>Confirm password<input name="confirm" type="password" required autoComplete="new-password" /></label>
      <button disabled={busy || !token}>Save password</button>
    </form>}<p role="alert">{message}</p></section></main>;
}
