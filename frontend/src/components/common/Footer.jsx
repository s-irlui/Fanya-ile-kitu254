import { Link } from "react-router-dom";

export default function Footer() {
  return (
    <footer className="site-footer">
      <div className="site-footer-inner">
        <div className="footer-brand">
          <Link to="/home" className="nav-logo">
            <div className="nav-logo-mark">
              <span className="logo-top" />
              <span className="logo-middle" />
              <span className="logo-bottom" />
            </div>

            <div className="nav-logo-text">
              <strong>Fanya ile</strong>
              <span>kitu254</span>
            </div>
          </Link>

          <p>
            Helping Kenyan creators turn community support into
            momentum.
          </p>
        </div>

        <div className="footer-links">
          <div>
            <strong>Platform</strong>
            <Link to="/explore">Creators</Link>
            <Link to="/signup">Get started</Link>
            <Link to="/login">Sign in</Link>
          </div>

          <div>
            <strong>Creator</strong>
            <Link to="/dashboard">Dashboard</Link>
            <Link to="/dashboard/transactions">
              Transactions
            </Link>
            <Link to="/dashboard/profile">
              Edit profile
            </Link>
          </div>

          <div>
            <strong>Help & account</strong>
            <Link to="/faq">Help & fees</Link>
            <Link to="/terms">Terms of service</Link>
            <Link to="/privacy">Privacy notice</Link>
            <Link to="/dashboard/tools">Account & support</Link>
            <Link to="/dashboard/settings">Settings</Link>
            <Link to="/forgot-password">
              Reset password
            </Link>
          </div>
        </div>
      </div>

      <div className="footer-bottom">
        <span>
          © 2026 Fanya ile kitu254
        </span>

        <span>Made for Kenyan creators 🇰🇪</span>
      </div>
    </footer>
  );
}