import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
export default function VerifyEmail() {
  const [token] = useState(() => {
    const value = location.hash.slice(1);
    return value;
  });
  useEffect(() => { history.replaceState(null, "", location.pathname); }, []);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  async function verify() {
    setBusy(true);
    try { await api("/api/me/verification/confirm", { method: "POST", body: JSON.stringify({ kind: "email", token }) }); setNotice("Your email is verified."); }
    catch (err) { setNotice(err.message); }
    finally { setBusy(false); }
  }
  return <main className="tools-page"><section className="tools-card"><h1>Verify your email</h1><p>Sign in to the account that requested this link, then confirm below. Links expire after 10 minutes.</p><button disabled={busy || !token} onClick={verify}>Verify my email</button><p role="status">{notice}</p><Link to="/dashboard/tools">Back to account protection</Link></section></main>;
}
