import { useEffect, useRef, useState } from "react";
import { Menu, X } from "lucide-react";
import { useAuth } from "../../Auth";
import { Link, NavLink, useLocation } from "react-router-dom";

export default function Navbar() {
  const { user, logout } = useAuth();
  const [error, setError] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const toggle = useRef(null);
  const location = useLocation();

  useEffect(() => { setMenuOpen(false); }, [location.pathname, location.hash]);
  function closeOnEscape(event) {
    if (event.key === "Escape" && menuOpen) {
      setMenuOpen(false);
      toggle.current?.focus();
    }
  }

  return (
    <header className="site-header">
      <nav className="site-navbar" aria-label="Main navigation" onKeyDown={closeOnEscape}>
        <Link to="/home" className="nav-logo" aria-label="Fanya ile kitu 254 home">
          <div className="nav-logo-mark" aria-hidden="true">
            <span className="logo-top" /><span className="logo-middle" /><span className="logo-bottom" />
          </div>
          <div className="nav-logo-text"><strong>Fanya ile</strong><span>kitu254</span></div>
        </Link>
        <button className="nav-menu-toggle" type="button" ref={toggle}
          aria-label={menuOpen ? "Close navigation" : "Open navigation"}
          aria-controls="main-navigation-menu" aria-expanded={menuOpen}
          onClick={() => setMenuOpen(open => !open)}>
          {menuOpen ? <X size={22} /> : <Menu size={22} />}
        </button>
        <div id="main-navigation-menu" className={`nav-menu${menuOpen ? " is-open" : ""}`}
          onClick={event => { if (event.target.closest("a")) setMenuOpen(false); }}>
          <div className="nav-links">
            <NavLink to="/home">Home</NavLink>
            <NavLink to="/explore">Creators</NavLink>
            <a href="/home#how-it-works">How it Works</a>
            <a href="/home#about">About</a>
          </div>
          <div className="nav-actions">
            {error && <span role="alert">{error}</span>}
            {user ? <>
              <Link to="/dashboard" className="nav-start">Dashboard</Link>
              <button className="nav-login" type="button" onClick={() => logout().then(() => setMenuOpen(false)).catch(err => setError(err.message))}>Sign out</button>
            </> : <>
              <Link to="/login" className="nav-login">Sign in</Link>
              <Link to="/signup" className="nav-start">Get Started</Link>
            </>}
          </div>
        </div>
      </nav>
    </header>
  );
}
