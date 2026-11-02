import { Link, NavLink } from "react-router-dom";

export default function Navbar() {
  return (
    <header className="site-header">
      <nav className="site-navbar">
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

        <div className="nav-links">
          <NavLink to="/home">Home</NavLink>
          <NavLink to="/explore">Creators</NavLink>

          <a href="#how-it-works">
            How it Works
          </a>

          <a href="#about">
            About
          </a>
        </div>

        <div className="nav-actions">
          <Link to="/login" className="nav-login">
            Sign in
          </Link>

          <Link to="/signup" className="nav-start">
            Get Started
          </Link>
        </div>
      </nav>
    </header>
  );
}