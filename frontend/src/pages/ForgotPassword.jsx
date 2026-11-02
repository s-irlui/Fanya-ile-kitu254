import { api } from "../api";
import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Mail,
} from "lucide-react";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [submitted, setSubmitted] = useState(false);

  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const handleSubmit = async (event) => {
    event.preventDefault(); setBusy(true); setError("");
    try {
      await api("/api/auth/forgot-password", { method:"POST", body:JSON.stringify({ email }) });
      setSubmitted(true);
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  };

  return (
    <main className="forgot-page">
      <section className="forgot-card">
        <Link to="/login" className="forgot-back">
          <ArrowLeft size={16} />
          Back to sign in
        </Link>

        <div className="forgot-logo">
          <div className="brand-symbol">
            <span className="brand-symbol-green" />
            <span className="brand-symbol-black" />
            <span className="brand-symbol-red" />
          </div>

          <div className="auth-brand-text">
            <strong>Fanya ile</strong>
            <span>kitu254</span>
          </div>
        </div>

        {!submitted ? (
          <>
            <div className="forgot-heading">
              <span>Password recovery</span>

              <h1>Forgot your password?</h1>

              <p>
                Enter the email connected to your account and we'll
                send you a reset link.
              </p>
            </div>

            <form
              className="forgot-form"
              onSubmit={handleSubmit}
            >
              <label>Email address</label>

              <div className="input-wrap">
                <Mail size={18} />

                <input
                  type="email"
                  placeholder="you@example.com"
                  value={email}
                  onChange={(event) =>
                    setEmail(event.target.value)
                  }
                  required
                />
              </div>

              {error && <p role="alert">{error}</p>}<button disabled={busy} type="submit">
                Send reset link
                <ArrowRight size={18} />
              </button>
            </form>
          </>
        ) : (
          <div className="forgot-success">
            <div>
              <CheckCircle2 size={30} />
            </div>

            <h1>Recovery requested.</h1>

            <p>
              If an account exists, recovery instructions have been sent for{" "}
              <strong>{email}</strong>.
            </p>

            <Link to="/login">
              Return to sign in
            </Link>
          </div>
        )}
      </section>
    </main>
  );
}