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

const recentSupport = [
  {
    name: "Anonymous",
    message: "Keep creating 🔥",
    amount: 500,
    time: "10 mins ago",
  },
  {
    name: "Brian",
    message: "Love what you're building",
    amount: 250,
    time: "1 hour ago",
  },
  {
    name: "Wanjiku",
    message: "Big fan of your work 🙌",
    amount: 100,
    time: "3 hours ago",
  },
  {
    name: "Anonymous",
    message: "Fanya ile kitu!",
    amount: 200,
    time: "Yesterday",
  },
];

export default function Dashboard() {
  const copyProfileLink = async () => {
    const profileUrl = `${window.location.origin}/u/louis`;

    try {
      await navigator.clipboard.writeText(profileUrl);
      alert("Profile link copied");
    } catch {
      alert(profileUrl);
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
                <span> Louis.</span>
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

              <strong>KES 24,850</strong>

              <p>
                <TrendingUp size={14} />
                18% this month
              </p>
            </article>

            <article className="dashboard-stat-card">
              <div className="dashboard-stat-top">
                <span>Supporters</span>

                <div className="dashboard-stat-icon">
                  <Users size={20} />
                </div>
              </div>

              <strong>284</strong>

              <p>
                <TrendingUp size={14} />
                32 new supporters
              </p>
            </article>

            <article className="dashboard-stat-card">
              <div className="dashboard-stat-top">
                <span>Available balance</span>

                <div className="dashboard-stat-icon">
                  <ArrowUpRight size={20} />
                </div>
              </div>

              <strong>KES 18,400</strong>

              <p>Ready to withdraw</p>
            </article>
          </div>
        </div>
      </section>

      <section className="dashboard-content">
        <div className="dashboard-container dashboard-main-grid">
          <div className="dashboard-main-column">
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

              <div className="support-history">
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
                  LG
                </div>

                <div>
                  <strong>Louis Gitonga</strong>
                  <span>@louis</span>
                </div>
              </div>

              <p className="dashboard-profile-description">
                Building, creating and sharing ideas with a growing
                community.
              </p>

              <div className="dashboard-profile-link">
                <span>
                  fanyailekitu254.com/u/louis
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
                <Link to="/u/louis">
                  View page
                  <ArrowUpRight size={16} />
                </Link>

                <button type="button">
                  <QrCode size={17} />
                  QR
                </button>
              </div>
            </article>

            <article className="withdraw-card">
              <span>Available balance</span>

              <h3>KES 18,400</h3>

              <p>
                Withdraw your available creator balance securely.
              </p>

              <button type="button">
                Withdraw funds
                <ArrowUpRight size={17} />
              </button>
            </article>
          </aside>
        </div>
      </section>
    </main>
  );
}