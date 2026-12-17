import { api } from "../api";
import { useAuth } from "../Auth";
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Eye,
  EyeOff,
  LockKeyhole,
  Mail,
  User,
  AtSign,
  ArrowRight,
  ShieldCheck,
} from "lucide-react";

export default function Signup() {
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const navigate = useNavigate();

  const { setUser } = useAuth();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const errorRef = useRef(null);
  useEffect(() => { if (error) errorRef.current?.focus(); }, [error]);
  const handleSubmit = async (event) => {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    if (form.password !== form.confirmPassword) return setError("Passwords do not match.");
    setBusy(true); setError("");
    try {
      const result = await api("/api/auth/signup", { method: "POST", body: JSON.stringify({ ...form, username: form.username.trim().replace(/^@/, "").toLowerCase(), termsAccepted: form.termsAccepted === "on" }) });
      setUser(result.user);
      navigate("/dashboard", { replace: true });
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  };

  return (
    <main className="login-page">
      <section className="login-shell">
        {/* LEFT SIDE */}
        <div className="login-visual">
          <div className="login-overlay" />

          <div className="login-visual-content">
            <Link to="/home" className="auth-brand auth-brand-light">
              <div className="brand-symbol">
                <span className="brand-symbol-green" />
                <span className="brand-symbol-black" />
                <span className="brand-symbol-red" />
              </div>

              <div className="auth-brand-text">
                <strong>Fanya ile</strong>
                <span>kitu254</span>
              </div>
            </Link>

            <div className="login-hero-copy">
              <span className="login-kicker">
                Create · Share · Grow
              </span>

              <h1>
                Your talent deserves
                <span> support.</span>
              </h1>

              <p>
                Create your page, share your work and let your community
                support the journey.
              </p>
            </div>

            <div className="login-tagline">
              <strong>Create.</strong>
              <span>Share. Grow.</span>
            </div>

            <p className="login-footer-line">
              Built for Kenyan creators. 🇰🇪
            </p>
          </div>
        </div>

        {/* RIGHT SIDE */}
        <div className="login-panel signup-panel">
          <div className="login-panel-brand">
            <Link to="/home" className="auth-brand">
              <div className="brand-symbol">
                <span className="brand-symbol-green" />
                <span className="brand-symbol-black" />
                <span className="brand-symbol-red" />
              </div>

              <div className="auth-brand-text">
                <strong>Fanya ile</strong>
                <span>kitu254</span>
              </div>
            </Link>

            <p>
              Already have an account?{" "}
              <Link to="/login">Sign in</Link>
            </p>
          </div>

          <div className="login-form-wrap signup-form-wrap">
            <div className="login-heading">
              <span className="auth-eyebrow">
                Join the community 🇰🇪
              </span>

              <h2>Create your account</h2>

              <p>
                Start your creator journey with Fanya ile kitu254.
              </p>
            </div>

            <form onSubmit={handleSubmit} className="login-form">
              {error && <p id="signup-error" ref={errorRef} tabIndex={-1} role="alert" className="tools-error">{error}</p>}
              <div className="form-group"><label>M-Pesa mobile number</label><div className="input-wrap"><input name="phone" type="tel" required placeholder="0712345678" autoComplete="tel" /></div></div><div className="signup-name-grid">
                <div className="form-group">
                  <label>Full name</label>

                  <div className="input-wrap">
                    <User size={18} />

                    <input
                      type="text"
                      name="displayName" placeholder="Your name"
                      autoComplete="name"
                      required
                    />
                  </div>
                </div>

                <div className="form-group">
                  <label>Username</label>

                  <div className="input-wrap">
                    <AtSign size={18} />

                    <input
                      type="text"
                      name="username" placeholder="username" minLength={3} maxLength={25} pattern="@?[A-Za-z0-9_]{3,24}" title="Use 3–24 letters, numbers or underscores."
                      autoComplete="username"
                      required
                    />
                  </div>
                </div>
              </div>

              <div className="form-group">
                <label>Email address</label>

                <div className="input-wrap">
                  <Mail size={18} />

                  <input
                    type="email"
                    name="email" placeholder="you@example.com"
                    autoComplete="email"
                    required
                  />
                </div>
              </div>

              <div className="signup-name-grid">
                <div className="form-group">
                  <label>Password</label>

                  <div className="input-wrap">
                    <LockKeyhole size={18} />

                    <input
                      type={showPassword ? "text" : "password"}
                      name="password" placeholder="Password" minLength={8} maxLength={256} pattern="(?=.*[0-9]).{8,256}" title="Use at least 8 characters, including a number."
                      autoComplete="new-password"
                      required
                    />

                    <button
                      type="button"
                      className="password-toggle"
                      onClick={() =>
                        setShowPassword((current) => !current)
                      }
                    >
                      {showPassword ? (
                        <EyeOff size={18} />
                      ) : (
                        <Eye size={18} />
                      )}
                    </button>
                  </div>
                </div>

                <div className="form-group">
                  <label>Confirm</label>

                  <div className="input-wrap">
                    <LockKeyhole size={18} />

                    <input
                      type={showConfirmPassword ? "text" : "password"}
                      name="confirmPassword" placeholder="Repeat"
                      autoComplete="new-password"
                      required
                    />

                    <button
                      type="button"
                      className="password-toggle"
                      onClick={() =>
                        setShowConfirmPassword((current) => !current)
                      }
                    >
                      {showConfirmPassword ? (
                        <EyeOff size={18} />
                      ) : (
                        <Eye size={18} />
                      )}
                    </button>
                  </div>
                </div>
              </div>

              <p className="tools-muted">Username: 3–24 letters, numbers or underscores. Password: at least 8 characters, including a number.</p>
              <label className="terms-row">
                <input name="termsAccepted" type="checkbox" required />

                <span>
                  I agree to the <Link to="/terms" target="_blank" rel="noopener noreferrer">Terms of Service</Link> and <Link to="/privacy" target="_blank" rel="noopener noreferrer">Privacy Policy</Link>.
                </span>
              </label>

              <button disabled={busy} type="submit" className="login-submit">
                {busy ? "Creating account…" : "Create account"}
                <ArrowRight size={18} />
              </button>
            </form>

            <div className="security-note">
              <div className="security-icon">
                <ShieldCheck size={19} />
              </div>


            </div>
          </div>
        </div>
      </section>
    </main>
  );
}