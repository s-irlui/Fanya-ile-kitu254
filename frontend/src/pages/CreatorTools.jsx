import { useState } from "react";
import { Link } from "react-router-dom";
import { api, useRemote } from "../api";
import { useAuth } from "../Auth";
import { useLanguage } from "../Language";

export default function CreatorTools() {
  const { user, logout } = useAuth();
  const verification = useRemote("/api/me/verification", 10000);
  const closurePayouts = useRemote("/api/me/closure-payout", 10000);
  const support = useRemote("/api/me/support", 10000);
  const { data: info } = useRemote("/api/public-info");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const { t } = useLanguage();
  async function perform(action) {
    setBusy(true); setNotice(""); setError("");
    try { await action(); } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  function request(event, kind) {
    event.preventDefault();
    const form = event.currentTarget;
    perform(async () => {
      const result = await api("/api/me/verification/request", { method: "POST", body: JSON.stringify({ kind, password: new FormData(form).get("password") }) });
      form.reset(); setNotice(result.message);
    });
  }
  function confirm(event, kind) {
    event.preventDefault();
    const form = event.currentTarget;
    perform(async () => {
      await api("/api/me/verification/confirm", { method: "POST", body: JSON.stringify({ kind, token: new FormData(form).get("token") }) });
      form.reset(); verification.reload(); setNotice("Verified successfully.");
    });
  }
  function openCase(event) {
    event.preventDefault();
    const form = event.currentTarget;
    perform(async () => {
      const result = await api("/api/me/support", { method: "POST", body: JSON.stringify(Object.fromEntries(new FormData(form))) });
      setNotice("Support reference: " + result.id); form.reset(); support.reload();
    });
  }
  function requestFinalPayout(event) {
    event.preventDefault();
    const form = event.currentTarget;
    perform(async () => {
      await api("/api/me/closure-payout", { method: "POST", body: JSON.stringify({ password: new FormData(form).get("password") }) });
      form.reset(); closurePayouts.reload(); setNotice("Final payout requested. Your remaining available balance is reserved for operator settlement.");
    });
  }
  function closeAccount(event) {
    event.preventDefault();
    const form = event.currentTarget;
    perform(async () => {
      const result = await api("/api/me/close", { method: "POST", body: JSON.stringify(Object.fromEntries(new FormData(form))) });
      form.reset(); setNotice(result.message); verification.reload();
    });
  }
  return <main className="tools-page">
    <header className="tools-heading"><Link to="/dashboard">← {t("Dashboard", "Dashibodi")}</Link><span className="tools-eyebrow">FANYA ILE KITU254</span><h1>{t("Your account. Your peace of mind.", "Akaunti yako. Amani yako.")}</h1><p>{t("Protect your payouts and get help when you need it.", "Linda malipo yako na upate usaidizi unapohitaji.")}</p></header>
    <nav className="tools-tabs" aria-label="Account tools"><a href="#verification">{t("Verification", "Uthibitishaji")}</a><a href="#support">{t("Get support", "Pata usaidizi")}</a><Link to="/faq">FAQ & fees</Link><a href="#closure">Account closure</a></nav>
    <div aria-live="polite">{notice && <p className="tools-notice">{notice}</p>}</div>{error && <p role="alert" className="tools-error">{error}</p>}
    <section id="verification" className="tools-card"><h2>{t("Protect your account", "Linda akaunti yako")}</h2><p>Verify your email and M-Pesa number before a real withdrawal. Verification confirms access to the destination; it does not verify legal identity.</p>
      {verification.loading && <p role="status">Loading verification…</p>}{verification.error && <p role="alert">{verification.error}</p>}
      <div className="tools-grid">{["email", "phone"].map(kind => {
        const verified = verification.data?.[kind + "Verified"];
        const enabled = info?.[kind === "email" ? "emailEnabled" : "smsEnabled"];
        return <article key={kind} className="verification-option"><span className={verified ? "tools-badge verified" : "tools-badge"}>{verified ? "Verified" : "Not verified"}</span><h3>{kind === "email" ? "Email address" : "M-Pesa mobile number"}</h3><p>{user[kind]}</p>
          {!verified && <><form onSubmit={e => request(e, kind)} className="tools-form"><label>Current password<input name="password" type="password" autoComplete="current-password" required /></label><button disabled={busy || !enabled}>{kind === "email" ? "Send verification link" : "Send verification code"}</button>{info && !enabled && <p>Verification delivery is not available yet. Contact support.</p>}</form>
          {kind === "phone" ? <form onSubmit={e => confirm(e, kind)} className="tools-form"><label>{kind === "email" ? "Token from verification link" : "6-digit code"}<input name="token" required autoComplete="one-time-code" inputMode={kind === "phone" ? "numeric" : "text"} maxLength={kind === "phone" ? 6 : 200} /></label><button disabled={busy}>Confirm {kind}</button></form> : <p>Open the link in your email to finish verification.</p>}</>}
        </article>;
      })}</div><Link to="/dashboard/settings">Change your email or phone in Settings →</Link>
    </section>
    <section id="support" className="tools-card"><h2>{t("Talk to us", "Wasiliana nasi")}</h2><p>For a payment that is pending or under review, share its reference here before paying again. Never send your M-Pesa PIN or password.</p>
      <form className="tools-form" onSubmit={openCase}><label>Topic<select name="category"><option value="payment">Payment</option><option value="withdrawal">Withdrawal</option><option value="account">Account</option><option value="report">Report a profile</option><option value="other">Something else</option></select></label><label>Payment or withdrawal reference (optional)<input name="reference" maxLength={100} /></label><label>How can we help?<textarea name="message" rows={4} minLength={10} maxLength={4000} required /></label><button disabled={busy}>Send support request</button></form>
      <h3>Your requests</h3>{support.error && <p role="alert">{support.error}</p>}{support.loading && <p role="status">Loading requests…</p>}{support.data?.cases.length === 0 && <p>No support requests yet.</p>}
      {support.data?.cases.map(item => <article className="support-case" key={item.id}><span className="tools-badge">{item.status}</span><h4>{item.category} · {item.id}</h4><p>{item.message}</p>{item.reply && <blockquote>{item.reply}</blockquote>}<small>Updated {new Date(item.updated).toLocaleString("en-KE")}</small></article>)}
      <button type="button" className="tools-secondary" onClick={support.reload}>Refresh replies</button>
    </section>
    <section id="closure" className="tools-card"><h2>Close your account</h2><p>Requesting closure hides your public page and stops new contributions. You can still sign in to withdraw funds and contact support. Final closure follows resolution of your balance and pending payments; financial records are retained as described in the privacy notice.</p>
      {verification.data?.accountState === "closing" ? <p className="tools-notice">Closure is requested. Withdraw your remaining balance, then open a support request to complete closure.</p> : <form className="tools-form" onSubmit={closeAccount}><label>Current password<input name="password" type="password" autoComplete="current-password" required /></label><label>Type CLOSE to confirm<input name="confirmation" required pattern="CLOSE" /></label><button disabled={busy} className="tools-danger">Request account closure</button></form>}
      {verification.data?.accountState === "closing" && <><h3>Settle your remaining balance</h3><p>You can request a final payout even below the normal KES 500 withdrawal minimum. The operator will verify and settle it through the approved payment channel.</p><form className="tools-form" onSubmit={requestFinalPayout}><label>Current password<input name="password" type="password" autoComplete="current-password" required /></label><button disabled={busy}>Request final balance payout</button></form>{closurePayouts.data?.payouts.map(payout => <p key={payout.id}>KES {payout.amount} · {payout.status} · {payout.receipt || payout.id}</p>)}</>}
      {verification.data?.accountState === "closed" && <button onClick={logout}>Sign out</button>}
    </section>
  </main>;
}
