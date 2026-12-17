import CreatorInsights from "../components/common/CreatorInsights";
import { useState } from "react";
import { api, money, initials, useRemote, requestId, useProfileLink } from "../api";
import { useAuth } from "../Auth";
import ProfileQR from "../components/common/ProfileQR";
import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  Copy,
  QrCode,
  Users,
  Wallet,
  TrendingUp,
  Clock3,
  Pencil,
} from "lucide-react";

export default function Dashboard() {
  const { user } = useAuth();
  const { link: profileLink } = useProfileLink(user.username);
  const { data, error, loading, reload, refreshError } = useRemote("/api/me", 5000);
  const [showQR, setShowQR] = useState(false);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [requestKey, setRequestKey] = useState(() => requestId());
  const recentSupport = (data?.tips || []).filter(t => t.status === "paid").slice(0, 8).map(t => ({
    name: t.supporterName, message: t.message, amount: t.amount, time: new Date(t.createdAt).toLocaleString("en-KE")
  }));
  async function withdraw(event) {
    event.preventDefault(); setBusy(true); setNotice("");
    const form = Object.fromEntries(new FormData(event.currentTarget));
    try {
      await api("/api/withdrawals", { method: "POST", body: JSON.stringify({ amount: Number(form.amount), password: form.password, requestKey }) });
      setNotice("Withdrawal requested. Your balance is reserved until the payout is confirmed.");
      setRequestKey(requestId()); reload(); event.target.reset();
    } catch (err) { setNotice(err.message); } finally { setBusy(false); }
  }
  async function settle(id, outcome) {
    setBusy(true);
    try { await api("/api/withdrawals/" + id + "/simulate", { method: "POST", body: JSON.stringify({ outcome }) }); reload(); }
    catch (err) { setNotice(err.message); } finally { setBusy(false); }
  }

  const copyProfileLink = async () => {
    const profileUrl = profileLink;
    if (!profileUrl) return setNotice("Your share link is still loading. Please try again.");

    try {
      await navigator.clipboard.writeText(profileUrl);
      setNotice("Profile link copied.");
    } catch {
      setNotice(profileUrl);
    }
  };

  return (
    <main className="dashboard-page">
      <section className="dashboard-hero">
        <div className="dashboard-container">
          <div className="dashboard-welcome">
            <div>
              <span className="dashboard-eyebrow">
                Creator dashboard
              </span>

              <h1>
                Karibu back,
                <span> {user.displayName.split(" ")[0]}.</span>
              </h1>

              <p>
                Here's what your community has been doing lately.
              </p>
            </div>

            <Link
              to="/dashboard/profile"
              className="dashboard-edit-btn"
            >
              <Pencil size={17} />
              Edit profile
            </Link>
          </div>

          <div className="dashboard-stats">
            <article className="dashboard-stat-card">
              <div className="dashboard-stat-top">
                <span>Total support</span>

                <div className="dashboard-stat-icon">
                  <Wallet size={20} />
                </div>
              </div>

              <strong>{money(data?.stats.total)}</strong>

              <p>
                <TrendingUp size={14} />
                Confirmed support
              </p>
            </article>

            <article className="dashboard-stat-card">
              <div className="dashboard-stat-top">
                <span>Supporters</span>

                <div className="dashboard-stat-icon">
                  <Users size={20} />
                </div>
              </div>

              <strong>{data?.stats.count || 0}</strong>

              <p>
                <TrendingUp size={14} />
                Confirmed contributions
              </p>
            </article>

            <article className="dashboard-stat-card">
              <div className="dashboard-stat-top">
                <span>Available balance</span>

                <div className="dashboard-stat-icon">
                  <ArrowUpRight size={20} />
                </div>
              </div>

              <strong>{money(data?.stats.balance)}</strong>

              <p>Withdraw from KES 500</p>
            </article>
          </div>
        </div>
      </section>

      {data?.paymentMode === "daraja-sandbox" && <p className="tools-notice" role="status">Daraja sandbox test environment. Balances and payouts here are for testing.</p>}
      {refreshError && <p className="tools-notice" role="status">Updates are temporarily interrupted. Your last confirmed balance is shown; retrying automatically.</p>}<section className="dashboard-content">
        <div className="dashboard-container dashboard-main-grid">
          <div className="dashboard-main-column">
            <nav className="onboarding-steps" aria-label="Creator next steps"><Link to="/dashboard/profile">1. Make your page yours</Link><Link to="/dashboard/tools#verification">2. Protect your payouts</Link><button type="button" onClick={() => setShowQR(true)}>3. Share your QR</button></nav>
            <CreatorInsights />
            <article className="dashboard-panel">
              <div className="dashboard-panel-heading">
                <div>
                  <span>Recent activity</span>
                  <h2>Latest support</h2>
                </div>

                <Link to="/dashboard/transactions">
                  View all
                  <ArrowUpRight size={16} />
                </Link>
              </div>

              <div className="support-history">{loading && <p role="status">Loading payments…</p>}{error && <p role="alert">{error}</p>}{!loading && !error && !recentSupport.length && <p>No confirmed support yet. Share your page to get started.</p>}
                {recentSupport.map((support, index) => (
                  <div
                    className="support-history-item"
                    key={`${support.name}-${index}`}
                  >
                    <div className="support-history-avatar">
                      {support.name === "Anonymous"
                        ? "A"
                        : support.name.charAt(0)}
                    </div>

                    <div className="support-history-copy">
                      <strong>{support.name}</strong>

                      <p>{support.message}</p>

                      <span>
                        <Clock3 size={12} />
                        {support.time}
                      </span>
                    </div>

                    <strong className="support-history-amount">
                      + KES {support.amount}
                    </strong>
                  </div>
                ))}
              </div>
            </article>
          </div>

          <aside className="dashboard-sidebar">
            <article className="dashboard-profile-card">
              <div className="dashboard-profile-header">
                <div className="dashboard-profile-avatar">
                  {initials(user.displayName)}
                </div>

                <div>
                  <strong>{user.displayName}</strong>
                  <span>@{user.username}</span>
                </div>
              </div>

              <p className="dashboard-profile-description">
                {user.bio || "Tell supporters about yourself in Edit profile."}
              </p>

              <div className="dashboard-profile-link">
                <span>
                  {profileLink || "Preparing share link…"}
                </span>

                <button
                  type="button"
                  onClick={copyProfileLink}
                  aria-label="Copy profile link"
                >
                  <Copy size={16} />
                </button>
              </div>

              <div className="dashboard-profile-actions">
                <Link to={`/u/${user.username}`}>
                  View page
                  <ArrowUpRight size={16} />
                </Link>

                <button type="button" onClick={() => setShowQR(v => !v)}>
                  <QrCode size={17} />
                  QR
                </button>
              </div>
            </article>

            {showQR && <ProfileQR username={user.username} displayName={user.displayName} />}<article className="withdraw-card">
              <span>Available balance</span>

              <h3>{money(data?.stats.balance)}</h3>

              <p>
                Minimum KES 500. Requests reserve your balance while payout is processed. {data?.paymentMode === "simulation" && "Simulation only — no money moves."}
              </p>

              <form className="workflow-form" onSubmit={withdraw}>
                <label>Amount (KES)<input name="amount" type="number" min="500" max={data?.stats.balance || 0} step="1" required /></label>
                <label>Current password<input name="password" type="password" autoComplete="current-password" required /></label>
                <button disabled={busy || !data?.stats.withdrawable || data?.paymentMode === "disabled"} type="submit">Request withdrawal <ArrowUpRight size={17} /></button>
              </form>
              <p role="status">{notice}</p>
              {(data?.withdrawals || []).map(w => <div key={w.id}><p>{money(w.amount)} · {w.status} · {w.phone}</p><p className="payout-reference">Reference: {w.id}</p>{w.receipt && <p className="payout-receipt">Receipt: {w.receipt}</p>}
                {data.paymentMode === "simulation" && w.status === "requested" && <><button disabled={busy} onClick={() => settle(w.id,"paid")}>Simulate payout</button><button disabled={busy} onClick={() => settle(w.id,"failed")}>Simulate failure</button></>}
              </div>)}

            </article>
          </aside>
        </div>
      </section>
    </main>
  );
}