import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  Bell,
  Check,
  Eye,
  EyeOff,
  LockKeyhole,
  Mail,
  Save,
  ShieldCheck,
  Smartphone,
  Trash2,
  UserRound,
} from "lucide-react";

export default function Settings() {
  const [email, setEmail] = useState("louis@example.com");
  const [phone, setPhone] = useState("0712345678");

  const [notifications, setNotifications] = useState({
    support: true,
    withdrawals: true,
    updates: false,
  });

  const [showPassword, setShowPassword] = useState(false);
  const [saved, setSaved] = useState(false);

  const handleSave = (event) => {
    event.preventDefault();
    setSaved(true);
  };

  return (
    <main className="settings-page">
      <section className="dashboard-subpage-hero">
        <div className="dashboard-container">
          <Link to="/dashboard" className="dashboard-back-link">
            <ArrowLeft size={16} />
            Dashboard
          </Link>

          <div className="dashboard-subpage-heading">
            <div>
              <span>Account</span>
              <h1>Settings.</h1>
              <p>
                Manage your account, security and creator preferences.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section className="settings-content">
        <div className="dashboard-container settings-layout">
          <div className="settings-nav">
            <a href="#account">
              <UserRound size={17} />
              Account
            </a>

            <a href="#notifications">
              <Bell size={17} />
              Notifications
            </a>

            <a href="#security">
              <ShieldCheck size={17} />
              Security
            </a>

            <a href="#danger">
              <Trash2 size={17} />
              Account actions
            </a>
          </div>

          <form className="settings-sections" onSubmit={handleSave}>
            <article className="settings-card" id="account">
              <div className="settings-card-heading">
                <div className="settings-icon">
                  <UserRound size={20} />
                </div>

                <div>
                  <h2>Account information</h2>
                  <p>Update your email and mobile number.</p>
                </div>
              </div>

              <div className="profile-field">
                <label>Email address</label>

                <div className="profile-input-wrap">
                  <Mail size={17} />

                  <input
                    type="email"
                    value={email}
                    onChange={(event) =>
                      setEmail(event.target.value)
                    }
                  />
                </div>
              </div>

              <div className="profile-field">
                <label>M-Pesa mobile number</label>

                <div className="profile-input-wrap">
                  <Smartphone size={17} />

                  <input
                    type="tel"
                    value={phone}
                    onChange={(event) =>
                      setPhone(event.target.value)
                    }
                  />
                </div>

                <small>
                  This number will later be used for creator withdrawals.
                </small>
              </div>
            </article>

            <article
              className="settings-card"
              id="notifications"
            >
              <div className="settings-card-heading">
                <div className="settings-icon">
                  <Bell size={20} />
                </div>

                <div>
                  <h2>Notifications</h2>
                  <p>Choose what you want to hear about.</p>
                </div>
              </div>

              <div className="settings-toggle-row">
                <div>
                  <strong>New supporter notifications</strong>
                  <span>
                    Get notified whenever someone supports you.
                  </span>
                </div>

                <label className="switch">
                  <input
                    type="checkbox"
                    checked={notifications.support}
                    onChange={() =>
                      setNotifications((current) => ({
                        ...current,
                        support: !current.support,
                      }))
                    }
                  />

                  <span />
                </label>
              </div>

              <div className="settings-toggle-row">
                <div>
                  <strong>Withdrawal notifications</strong>
                  <span>
                    Receive updates about payout activity.
                  </span>
                </div>

                <label className="switch">
                  <input
                    type="checkbox"
                    checked={notifications.withdrawals}
                    onChange={() =>
                      setNotifications((current) => ({
                        ...current,
                        withdrawals: !current.withdrawals,
                      }))
                    }
                  />

                  <span />
                </label>
              </div>

              <div className="settings-toggle-row">
                <div>
                  <strong>Product updates</strong>
                  <span>
                    Hear about new Fanya ile kitu254 features.
                  </span>
                </div>

                <label className="switch">
                  <input
                    type="checkbox"
                    checked={notifications.updates}
                    onChange={() =>
                      setNotifications((current) => ({
                        ...current,
                        updates: !current.updates,
                      }))
                    }
                  />

                  <span />
                </label>
              </div>
            </article>

            <article className="settings-card" id="security">
              <div className="settings-card-heading">
                <div className="settings-icon">
                  <LockKeyhole size={20} />
                </div>

                <div>
                  <h2>Password & security</h2>
                  <p>Keep your creator account protected.</p>
                </div>
              </div>

              <div className="profile-field">
                <label>Current password</label>

                <div className="profile-input-wrap">
                  <LockKeyhole size={17} />

                  <input
                    type={showPassword ? "text" : "password"}
                    placeholder="Current password"
                  />

                  <button
                    type="button"
                    className="settings-password-toggle"
                    onClick={() =>
                      setShowPassword((current) => !current)
                    }
                  >
                    {showPassword ? (
                      <EyeOff size={17} />
                    ) : (
                      <Eye size={17} />
                    )}
                  </button>
                </div>
              </div>

              <div className="profile-form-grid">
                <div className="profile-field">
                  <label>New password</label>

                  <input
                    type="password"
                    placeholder="New password"
                  />
                </div>

                <div className="profile-field">
                  <label>Confirm password</label>

                  <input
                    type="password"
                    placeholder="Repeat password"
                  />
                </div>
              </div>
            </article>

            <article
              className="settings-card danger-card"
              id="danger"
            >
              <div className="settings-card-heading">
                <div className="settings-icon danger-icon">
                  <Trash2 size={20} />
                </div>

                <div>
                  <h2>Account actions</h2>
                  <p>
                    Permanent actions affecting your account.
                  </p>
                </div>
              </div>

              <div className="danger-row">
                <div>
                  <strong>Delete creator account</strong>

                  <p>
                    Your page, transactions and creator data would
                    eventually be permanently deleted.
                  </p>
                </div>

                <button type="button">
                  Delete account
                </button>
              </div>
            </article>

            <div className="settings-save-row">
              {saved && (
                <span>
                  <Check size={15} />
                  Settings saved
                </span>
              )}

              <button type="submit">
                <Save size={17} />
                Save settings
              </button>
            </div>
          </form>
        </div>
      </section>
    </main>
  );
}