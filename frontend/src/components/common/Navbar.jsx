import { useState } from "react";
import { useAuth } from "../../Auth";
import { Link, NavLink } from "react-router-dom";

export default function Navbar() {
  const { user, logout } = useAuth();
  const [error, setError] = useState("");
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

          <a href="/home#how-it-works">
            How it Works
          </a>

          <a href="/home#about">
            About
          </a>
        </div>

        <div className="nav-actions">{error && <span role="alert">{error}</span>}{user ? <><Link to="/dashboard" className="nav-start">Dashboard</Link><button className="nav-login" onClick={() => logout().catch(err => setError(err.message))}>Sign out</button></> : <>
          <Link to="/login" className="nav-login">
            Sign in
          </Link>

          <Link to="/signup" className="nav-start">
            Get Started
          </Link></> }
        </div>
      </nav>
    </header>
  );
}