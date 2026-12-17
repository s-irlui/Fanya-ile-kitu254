import { useState } from "react";
import { Link } from "react-router-dom";
import { api, money, useRemote } from "../api";
import { useAuth } from "../Auth";

export default function AdminDashboard() {
  const { user } = useAuth();
  const { data, loading, error, refreshError, reload } = useRemote("/api/admin/overview", 10000);
  const [search, setSearch] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");

  async function submit(event, endpoint, extra, success) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    setBusy(true); setNotice(""); setActionError("");
    try {
      await api(endpoint, { method: "POST", body: JSON.stringify({ ...values, ...extra,
        close: values.close === "on" }) });
      form.reset(); setNotice(success); reload();
    } catch (err) { setActionError(err.message); } finally { setBusy(false); }
  }

  const users = (data?.users || []).filter(item =>
    (item.username + " " + item.displayName + " " + item.email).toLowerCase().includes(search.toLowerCase()));
  const metrics = data ? [
    ["Creator clients", data.summary.creators], ["Confirmed support", money(data.summary.confirmedSupport)],
    ["Platform fees", money(data.summary.platformFees)], ["Pending payouts", data.summary.pendingPayouts],
    ["Open support cases", data.summary.openCases],
  ] : [];

  return <main className="tools-page admin-page">
    <header className="tools-heading">
      <span className="tools-badge verified">Administrator · @{user.username}</span>
      <h1>Platform overview</h1>
      <p>You manage the platform. Creator clients manage their own pages and earnings.</p>
      <Link to="/dashboard">Open your own creator workspace</Link>
    </header>
    <nav className="tools-tabs" aria-label="Admin sections">
      <a href="#admin-users">Clients</a><a href="#admin-payments">Payments</a>
      <a href="#admin-payouts">Withdrawals</a><a href="#admin-support">Support</a><a href="#admin-audit">Activity</a>
    </nav>
    {data?.paymentMode !== "daraja-live" && data && <p className="tools-notice" role="status">
      {data.paymentMode === "simulation" ? "Simulation environment. Payments and balances here are tests; no real money moves." :
       data.paymentMode === "daraja-sandbox" ? "Daraja sandbox environment. These are provider tests, not real funds." : "Payment collection is currently disabled."}
    </p>}
    {loading && <p role="status">Loading platform overview…</p>}
    {error && <p className="tools-error" role="alert">{error}</p>}
    {refreshError && <p role="status">Updates are interrupted. Showing the last confirmed overview; retrying automatically.</p>}
    {notice && <p className="tools-notice" role="status">{notice}</p>}
    {actionError && <p className="tools-error" role="alert">{actionError}</p>}
    {data && <>
      <dl className="admin-metrics">{metrics.map(([label,value]) => <div className="tools-card" key={label}>
        <dt>{label}</dt><dd>{value}</dd></div>)}</dl>

      <section id="admin-users" className="tools-card"><h2>Creator clients and administrators</h2>
        <p>Roles are assigned through the private server command. Public signup always creates a creator account.</p>
        <label className="admin-search">Find an account<input value={search} onChange={event=>setSearch(event.target.value)} placeholder="Name, username or email" type="search" /></label>
        <ul className="admin-records">{users.map(item => <li className="admin-record" key={item.id}>
          <div><h3>{item.displayName}</h3><p>@{item.username} · {item.email}</p>
            <span className="tools-badge">{item.role === "admin" ? "Administrator" : "Creator client"}</span>{" "}
            <span className="tools-badge">{item.state}</span></div>
          {item.role !== "admin" && ["active","restricted"].includes(item.state) && <form className="tools-form"
            onSubmit={event=>submit(event,"/api/admin/users/"+item.id+"/state",
              { state: item.state === "active" ? "restricted" : "active" }, "Account state updated.")}>
            <label>Reason<input name="reason" required minLength={5} maxLength={500} /></label>
            <label>Your admin password<input name="password" type="password" required autoComplete="current-password" /></label>
            <button disabled={busy}>{item.state === "active" ? "Restrict creator" : "Restore creator"}</button>
          </form>}
        </li>)}</ul>
        {!users.length && <p>No matching accounts.</p>}<p className="tools-muted">Showing up to 100 recent accounts.</p>
      </section>

      <section id="admin-payments" className="tools-card"><h2>Recent contributions</h2>
        <ul className="admin-records">{data.tips.map(item=><li className="admin-record" key={item.id}>
          <div><h3>{money(item.amount)} to @{item.username}</h3><p>Status: {item.status} · Fee: {money(item.fee)}</p>
          <p>Reference: {item.id}</p>{item.receipt && <p>Receipt: {item.receipt}</p>}
          <p>{new Date(item.created).toLocaleString("en-KE")}</p></div>
        </li>)}</ul>{!data.tips.length && <p>No contributions yet.</p>}
      </section>

      <section id="admin-payouts" className="tools-card"><h2>Creator withdrawals</h2>
        <p>Payouts are confirmed by provider callbacks or verified operator settlement. Viewing this page never sends money.</p>
        <ul className="admin-records">{data.payouts.map(item=><li className="admin-record" key={item.id}>
          <div><h3>{money(item.amount)} · @{item.username}</h3><p>Status: {item.status} · Phone ending {item.phoneEnding}</p>
          <p>Reference: {item.id}</p>{item.receipt && <p>Receipt: {item.receipt}</p>}</div>
        </li>)}</ul>{!data.payouts.length && <p>No withdrawal requests yet.</p>}
      </section>

      <section id="admin-support" className="tools-card"><h2>Support requests</h2>
        <ul className="admin-records">{data.cases.map(item=><li className="admin-record" key={item.id}>
          <div><h3>{item.category} · {item.username ? "@"+item.username : "Guest supporter"}</h3>
          <p>{item.email}</p><span className="tools-badge">{item.status}</span>
          <p>{item.message}</p><p>Case: {item.id}</p>{item.reference && <p>Payment reference: {item.reference}</p>}
          {item.reply && <blockquote>{item.reply}</blockquote>}</div>
          <form className="tools-form" onSubmit={event=>submit(event,"/api/admin/support/"+item.id+"/reply",{},"Reply saved and delivery queued.")}>
            <label>Reply<textarea name="message" rows={3} minLength={2} maxLength={4000} required /></label>
            <label>Your admin password<input name="password" type="password" required autoComplete="current-password" /></label>
            <label><input name="close" type="checkbox" defaultChecked={item.status === "closed"} /> Close this case</label>
            <button disabled={busy}>Send reply</button>
          </form>
        </li>)}</ul>{!data.cases.length && <p>No support cases yet.</p>}
      </section>

      <section id="admin-audit" className="tools-card"><h2>Recent platform activity</h2>
        <ul className="admin-records">{data.events.map((item,index)=><li className="admin-record" key={index}>
          <div><strong>{item.event}</strong><p>Reference: {item.reference}</p>
          <p>{new Date(item.created).toLocaleString("en-KE")}</p></div>
        </li>)}</ul>{!data.events.length && <p>No recorded activity yet.</p>}
      </section>
    </>}
  </main>;
}
