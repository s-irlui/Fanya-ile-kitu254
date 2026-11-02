import { creatorView, useRemote } from "../api";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Smartphone,
  Wallet,
  Users,
  Sparkles,
  MapPin,
} from "lucide-react";

export default function Home() {
  const { data, error, loading } = useRemote("/api/creators");
  const creators = (data?.creators || []).slice(0,3).map(creatorView);
  return (
    <>
      {/* HERO */}

      <section className="new-hero">
        <div className="new-hero-overlay" />

        <div className="new-hero-container">
          <div className="hero-content">
            <span className="hero-small-label">
              <Sparkles size={15} />
              Built for Kenyan creators
            </span>

            <h1>
              Kenyan
              <br />
              Creativity
              <br />
              <span>Matters.</span>
            </h1>

            <p>
              Support creators. Fuel dreams.
              <br />
              Build a brighter Kenya.
            </p>

            <div className="new-hero-actions">
              <Link to="/signup" className="hero-start-btn">
                Get Started
                <ArrowRight size={19} />
              </Link>

              <Link to="/explore" className="hero-explore-btn">
                Explore Creators
              </Link>
            </div>

            <div className="hero-numbers">
              <div>
                <strong>{data?.creators.length || 0}</strong>
                <span>Creators</span>
              </div>

              <div className="number-divider" />

              <div>
                <strong>{(data?.creators || []).reduce((n,c) => n+c.stats.count,0)}</strong>
                <span>Contributions</span>
              </div>

              <div className="number-divider" />

              <div>
                <strong>254</strong>
                <span>Built for Kenya</span>
              </div>
            </div>
          </div>

          <div className="hero-handwriting">
            <span>Create</span>
            <span>Share</span>
            <span>Grow</span>
          </div>
        </div>
      </section>

      {/* CREATOR SECTION */}

      <section className="creator-section">
        <div className="section-container">
          <div className="section-heading">
            <div>
              <span className="section-kicker">
                Discover talent
              </span>

              <h2>
                Creators worth
                <br />
                supporting.
              </h2>
            </div>

            <Link to="/explore" className="text-link">
              View all creators
              <ArrowRight size={17} />
            </Link>
          </div>

          <div className="creator-grid">{(error || loading) && <p role={error ? "alert" : "status"}>{error || "Loading creators…"}</p>}{!loading && !error && !creators.length && <p>Be the first creator to join the community.</p>}
            {creators.map((creator) => (
              <article
                key={creator.id}
                className="creator-card"
              >
                <div className="creator-avatar">
                  {creator.initials}
                </div>

                <span className="creator-category">
                  {creator.category}
                </span>

                <h3>{creator.name}</h3>

                <p className="creator-handle">
                  @{creator.username}
                </p>

                <p className="creator-location">
                  <MapPin size={14} />
                  {creator.location}, Kenya
                </p>

                <div className="creator-bottom">
                  <div>
                    <span>Community support</span>
                    <strong>{creator.support}</strong>
                  </div>

                  <Link to={`/u/${creator.username}`}>
                    Support
                  </Link>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* HOW IT WORKS */}

      <section
        className="how-section"
        id="how-it-works"
      >
        <div className="section-container">
          <div className="how-heading">
            <span className="section-kicker">
              How it works
            </span>

            <h2>
              Simple for creators.
              <br />
              Simple for supporters.
            </h2>

            <p>
              Create your page, share it with your
              community and receive support directly.
            </p>
          </div>

          <div className="how-grid">
            <article className="how-card">
              <span>01</span>

              <div className="how-icon">
                <Users size={24} />
              </div>

              <h3>Create your page</h3>

              <p>
                Build your creator profile and make it
                yours.
              </p>
            </article>

            <article className="how-card">
              <span>02</span>

              <div className="how-icon">
                <Smartphone size={24} />
              </div>

              <h3>Share your link</h3>

              <p>
                Send your Fanya ile kitu254 page anywhere
                your audience follows you.
              </p>
            </article>

            <article className="how-card">
              <span>03</span>

              <div className="how-icon">
                <Wallet size={24} />
              </div>

              <h3>Receive support</h3>

              <p>
                Your community can support what you do
                quickly and easily.
              </p>
            </article>
          </div>
        </div>
      </section>

      {/* ABOUT */}

      <section className="brand-story" id="about">
        <div className="brand-story-inner">
          <div>
            <span className="section-kicker">
              Made in Kenya
            </span>

            <h2>
              Talent is everywhere.
              <br />
              Opportunity should be too.
            </h2>
          </div>

          <p>
            Fanya ile kitu254 gives Kenyan creators a
            simple place to connect with the people who
            believe in their work and want to see them
            keep creating.
          </p>
        </div>
      </section>

      {/* CTA */}

      <section className="cta-section">
        <div className="cta-box">
          <div>
            <span>YOUR PAGE. YOUR COMMUNITY.</span>

            <h2>
              Ready to turn support
              into momentum?
            </h2>

            <p>
              Create your page and start sharing your
              work with the people who believe in it.
            </p>
          </div>

          <Link to="/signup" className="cta-button">
            Create your page
            <ArrowRight size={19} />
          </Link>
        </div>
      </section>
    </>
  );
}