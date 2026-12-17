import { Link } from "react-router-dom";
export default function NotFound() { return <main className="tools-page"><header className="tools-heading"><h1>Page not found</h1><p>This link may have changed. Explore creators or return to your dashboard.</p><Link to="/explore">Explore creators</Link> <Link to="/dashboard">Your dashboard</Link></header></main>; }
