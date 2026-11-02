import { api } from "../api";
import { useAuth } from "../Auth";
import { useState } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import {
  Eye,
  EyeOff,
  LockKeyhole,
  Mail,
  ArrowRight,
  ShieldCheck,
} from "lucide-react";

export default function Login() {
  const [showPassword, setShowPassword] = useState(false);

  const navigate = useNavigate();
  const location = useLocation();
  const { setUser } = useAuth();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const handleSubmit = async (event) => {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));

    setBusy(true); setError("");
    try {
      const result = await api("/api/auth/login", { method: "POST", body: JSON.stringify({ ...form, termsAccepted: form.termsAccepted === "on" }) });
      setUser(result.user);
      navigate(location.state?.from || "/dashboard", { replace: true });
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  };


  return (
    <main className="login-page">
      <section className="login-shell">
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
                Built for Kenyan Creators
              </span>

              <h1>
                Kenyan creativity
                <span> matters.</span>
              </h1>

              <p>
                Support creators. Fuel dreams. Build a brighter Kenya.
              </p>
            </div>

            <div className="login-tagline">
              <strong>Create.</strong>
              <span>Share. Grow.</span>
            </div>

            <p className="login-footer-line">
              Kenyan talent. Bigger possibilities. 🇰🇪
            </p>
          </div>
        </div>

        <div className="login-panel">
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
              Don't have an account?{" "}
              <Link to="/signup">Sign up</Link>
            </p>
          </div>

          <div className="login-form-wrap">
            <div className="login-heading">
              <span className="auth-eyebrow">Welcome back 👋</span>

              <h2>Sign in to your account</h2>

              <p>
                Continue your journey. Your creativity matters.
              </p>
            </div>

            <form onSubmit={handleSubmit} className="login-form">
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

              <div className="form-group">
                <label>Password</label>

                <div className="input-wrap">
                  <LockKeyhole size={18} />

                  <input
                    type={showPassword ? "text" : "password"}
                    name="password" placeholder="Your password"
                    autoComplete="current-password"
                    required
                  />

                  <button
                    type="button"
                    className="password-toggle"
                    aria-label="Toggle password visibility"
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

              <div className="login-options">
                <label className="remember-row">
                  <input type="checkbox" />
                  <span>Remember me</span>
                </label>

                <Link to="/forgot-password">
                  Forgot password?
                </Link>
              </div>

              {error && <p role="alert">{error}</p>}<button disabled={busy} type="submit" className="login-submit">
                Sign in
                <ArrowRight size={18} />
              </button>
            </form>

            <div className="security-note">
              <div className="security-icon">
                <ShieldCheck size={19} />
              </div>

              <div>
                <strong>Secure access</strong>

                <p>
                  Your account information is protected.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}