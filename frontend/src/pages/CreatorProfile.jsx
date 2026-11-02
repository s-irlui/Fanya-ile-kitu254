import { useState } from "react";
import { useParams } from "react-router-dom";
import {
  MapPin,
  Share2,
  QrCode,
  Heart,
  Smartphone,
  CheckCircle2,
} from "lucide-react";

const creatorData = {
  amani: {
    name: "Amani Muthoni",
    username: "amani",
    category: "Musician",
    location: "Nairobi",
    initials: "AM",
    bio: "Singer, songwriter and storyteller creating music inspired by everyday Kenyan life.",
    supporters: 184,
    support: "KES 12,450",
  },

  kevcreates: {
    name: "Kevin Otieno",
    username: "kevcreates",
    category: "Content Creator",
    location: "Kisumu",
    initials: "KO",
    bio: "Digital creator sharing stories, ideas and everyday Kenyan experiences through content.",
    supporters: 126,
    support: "KES 8,900",
  },

  wanjikuart: {
    name: "Wanjiku Njeri",
    username: "wanjikuart",
    category: "Artist",
    location: "Nakuru",
    initials: "WN",
    bio: "Visual artist creating bold Kenyan-inspired illustrations and expressive artwork.",
    supporters: 98,
    support: "KES 6,300",
  },
};

const supportAmounts = [50, 100, 150, 200, 250, 500];

export default function CreatorProfile() {
  const { username } = useParams();

  const creator =
    creatorData[username] || {
      name: "Kenyan Creator",
      username: username || "creator",
      category: "Creator",
      location: "Kenya",
      initials: "KC",
      bio: "Creating, sharing and building something meaningful with the community.",
      supporters: 0,
      support: "KES 0",
    };

  const [selectedAmount, setSelectedAmount] = useState(100);
  const [customAmount, setCustomAmount] = useState("");
  const [supporterName, setSupporterName] = useState("");
  const [message, setMessage] = useState("");
  const [phone, setPhone] = useState("");

  const finalAmount = customAmount || selectedAmount;

  const handleSupport = (event) => {
    event.preventDefault();

    console.log({
      creator: creator.username,
      amount: finalAmount,
      supporterName,
      message,
      phone,
    });

    alert(
      `M-Pesa payment request for KES ${finalAmount} will be connected to the backend next.`
    );
  };

  return (
    <main className="creator-profile-page">
      <section className="creator-profile-hero">
        <div className="creator-profile-inner">
          <div className="creator-profile-main">
            <div className="creator-profile-avatar">
              {creator.initials}
            </div>

            <div className="creator-profile-info">
              <span className="creator-profile-category">
                {creator.category}
              </span>

              <h1>{creator.name}</h1>

              <p className="creator-profile-handle">
                @{creator.username}
              </p>

              <p className="creator-profile-location">
                <MapPin size={15} />
                {creator.location}, Kenya
              </p>

              <p className="creator-profile-bio">
                {creator.bio}
              </p>

              <div className="creator-profile-stats">
                <div>
                  <strong>{creator.supporters}</strong>
                  <span>Supporters</span>
                </div>

                <div>
                  <strong>{creator.support}</strong>
                  <span>Total support</span>
                </div>
              </div>
            </div>
          </div>

          <div className="creator-profile-actions">
            <button type="button">
              <Share2 size={18} />
              Share
            </button>

            <button type="button">
              <QrCode size={18} />
              QR Code
            </button>
          </div>
        </div>
      </section>

      <section className="support-section">
        <div className="support-page-grid">
          <div className="support-copy">
            <span className="support-eyebrow">
              <Heart size={15} />
              Support this creator
            </span>

            <h2>
              Fanyia {creator.name.split(" ")[0]} ile kitu.
            </h2>

            <p>
              Your support helps {creator.name.split(" ")[0]} keep
              creating and sharing more with the community.
            </p>

            <div className="support-points">
              <div>
                <CheckCircle2 size={18} />

                <span>
                  No supporter account needed
                </span>
              </div>

              <div>
                <CheckCircle2 size={18} />

                <span>
                  Simple M-Pesa checkout
                </span>
              </div>

              <div>
                <CheckCircle2 size={18} />

                <span>
                  Send a message with your support
                </span>
              </div>
            </div>
          </div>

          <form
            className="support-payment-card"
            onSubmit={handleSupport}
          >
            <div className="support-payment-heading">
              <div>
                <span>Support amount</span>
                <h3>
                  KES {finalAmount || 0}
                </h3>
              </div>

              <div className="support-payment-icon">
                <Smartphone size={22} />
              </div>
            </div>

            <div className="support-amount-grid">
              {supportAmounts.map((amount) => (
                <button
                  key={amount}
                  type="button"
                  className={
                    selectedAmount === amount &&
                    !customAmount
                      ? "active"
                      : ""
                  }
                  onClick={() => {
                    setSelectedAmount(amount);
                    setCustomAmount("");
                  }}
                >
                  KES {amount}
                </button>
              ))}
            </div>

            <div className="support-field">
              <label>Custom amount</label>

              <div className="support-input">
                <span>KES</span>

                <input
                  type="number"
                  min="10"
                  placeholder="Enter amount"
                  value={customAmount}
                  onChange={(event) =>
                    setCustomAmount(event.target.value)
                  }
                />
              </div>
            </div>

            <div className="support-field">
              <label>Your name</label>

              <input
                type="text"
                placeholder="Optional"
                value={supporterName}
                onChange={(event) =>
                  setSupporterName(event.target.value)
                }
              />
            </div>

            <div className="support-field">
              <label>Message</label>

              <textarea
                rows="3"
                placeholder={`Say something nice to ${creator.name.split(" ")[0]}`}
                value={message}
                onChange={(event) =>
                  setMessage(event.target.value)
                }
              />
            </div>

            <div className="support-field">
              <label>M-Pesa phone number</label>

              <input
                type="tel"
                placeholder="07XX XXX XXX"
                value={phone}
                onChange={(event) =>
                  setPhone(event.target.value)
                }
                required
              />
            </div>

            <button
              type="submit"
              className="support-pay-button"
            >
              Pay KES {finalAmount || 0} with M-Pesa
            </button>

            <p className="support-payment-note">
              You’ll receive an M-Pesa prompt on your phone.
            </p>
          </form>
        </div>
      </section>
    </main>
  );
}