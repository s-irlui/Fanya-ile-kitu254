import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  Search,
  MapPin,
  ArrowRight,
  Sparkles,
} from "lucide-react";

const creators = [
  {
    name: "Amani Muthoni",
    username: "amani",
    category: "Musician",
    location: "Nairobi",
    support: "KES 12,450",
    initials: "AM",
  },
  {
    name: "Kevin Otieno",
    username: "kevcreates",
    category: "Content Creator",
    location: "Kisumu",
    support: "KES 8,900",
    initials: "KO",
  },
  {
    name: "Wanjiku Njeri",
    username: "wanjikuart",
    category: "Artist",
    location: "Nakuru",
    support: "KES 6,300",
    initials: "WN",
  },
  {
    name: "Brian Mwangi",
    username: "brianshots",
    category: "Photographer",
    location: "Nairobi",
    support: "KES 10,200",
    initials: "BM",
  },
  {
    name: "Sheila Achieng",
    username: "sheilaspeaks",
    category: "Podcaster",
    location: "Mombasa",
    support: "KES 7,850",
    initials: "SA",
  },
  {
    name: "Jay Kibet",
    username: "jayvisuals",
    category: "Videographer",
    location: "Eldoret",
    support: "KES 9,600",
    initials: "JK",
  },
];

const categories = [
  "All",
  "Musician",
  "Content Creator",
  "Artist",
  "Photographer",
  "Podcaster",
  "Videographer",
];

export default function Explore() {
  const [search, setSearch] = useState("");
  const [activeCategory, setActiveCategory] = useState("All");

  const filteredCreators = useMemo(() => {
    return creators.filter((creator) => {
      const matchesSearch =
        creator.name.toLowerCase().includes(search.toLowerCase()) ||
        creator.username.toLowerCase().includes(search.toLowerCase()) ||
        creator.location.toLowerCase().includes(search.toLowerCase());

      const matchesCategory =
        activeCategory === "All" || creator.category === activeCategory;

      return matchesSearch && matchesCategory;
    });
  }, [search, activeCategory]);

  return (
    <main className="explore-page">
      <section className="explore-hero">
        <div className="explore-hero-inner">
          <span className="explore-kicker">
            <Sparkles size={15} />
            Discover Kenyan talent
          </span>

          <h1>
            Find creators worth
            <span> supporting.</span>
          </h1>

          <p>
            Discover musicians, artists, photographers, creators and
            storytellers building something special across Kenya.
          </p>

          <div className="explore-search">
            <Search size={19} />

            <input
              type="text"
              placeholder="Search creators, usernames or locations"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>
        </div>
      </section>

      <section className="explore-content">
        <div className="section-container">
          <div className="category-tabs">
            {categories.map((category) => (
              <button
                key={category}
                type="button"
                className={activeCategory === category ? "active" : ""}
                onClick={() => setActiveCategory(category)}
              >
                {category}
              </button>
            ))}
          </div>

          <div className="explore-heading-row">
            <div>
              <span>Discover creators</span>
              <h2>Featured across Kenya</h2>
            </div>

            <p>
              {filteredCreators.length} creator
              {filteredCreators.length === 1 ? "" : "s"} found
            </p>
          </div>

          <div className="explore-grid">
            {filteredCreators.map((creator) => (
              <article
                className="explore-creator-card"
                key={creator.username}
              >
                <div className="explore-card-top">
                  <div className="explore-avatar">
                    {creator.initials}
                  </div>

                  <span className="explore-category">
                    {creator.category}
                  </span>
                </div>

                <div className="explore-card-content">
                  <h3>{creator.name}</h3>

                  <p className="explore-username">
                    @{creator.username}
                  </p>

                  <p className="explore-location">
                    <MapPin size={14} />
                    {creator.location}, Kenya
                  </p>

                  <div className="explore-support">
                    <span>Community support</span>
                    <strong>{creator.support}</strong>
                  </div>

                  <Link
                    to={`/u/${creator.username}`}
                    className="explore-support-btn"
                  >
                    View creator
                    <ArrowRight size={17} />
                  </Link>
                </div>
              </article>
            ))}
          </div>

          {filteredCreators.length === 0 && (
            <div className="explore-empty">
              <h3>No creators found</h3>
              <p>Try another search or category.</p>
            </div>
          )}
        </div>
      </section>
    </main>
  );
}