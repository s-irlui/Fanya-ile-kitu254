import { Link } from "react-router-dom";
import { useLanguage } from "../Language";
import { api, creatorView, useRemote, requestId } from "../api";
import ProfileQR from "../components/common/ProfileQR";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import {
  MapPin,
  Share2,
  QrCode,
  Heart,
  Smartphone,
  CheckCircle2,
} from "lucide-react";

const supportAmounts = [50, 100, 150, 200, 250, 500];

export default function CreatorProfile() {
  const { username } = useParams();
  const { t } = useLanguage();
  useEffect(() => { api("/api/creators/" + username + "/view", { method: "POST", body: "{}" }).catch(() => {}); }, [username]);

  const { data, error, loading, reload } = useRemote("/api/creators/" + username, 15000);
  const creator = data ? creatorView({ ...data.creator, stats: data.stats }) : null;
  const [showQR, setShowQR] = useState(false);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [anonymous, setAnonymous] = useState(false);
  const [checkout, setCheckout] = useState(null);
  const [config, setConfig] = useState(null);
  useEffect(() => {
    api("/api/config").then(setConfig).catch(err => setNotice(err.message));
    try { setCheckout(JSON.parse(sessionStorage.getItem("fk254_checkout_" + username)) || null); }
    catch { setCheckout(null); }
    setNotice("");
  }, [username]);
  useEffect(() => {
    if (!checkout?.tip || !["pending","review"].includes(checkout.tip.status) || checkout.paymentMode === "simulation") return;
    let active = true;
    let checking = false;
    const timer = setInterval(async () => {
      if (document.hidden || checking) return;
      checking = true;
      try {
        const result = await api("/api/tips/" + checkout.tip.id, { headers: { "X-Checkout-Token": checkout.checkoutToken } });
        if (active && result.tip.status !== checkout.tip.status) {
          const next = { ...checkout, tip: result.tip };
          setCheckout(next);
          sessionStorage.setItem("fk254_checkout_" + username, JSON.stringify(next));
          reload();
        }
      } catch (err) { if (active) setNotice(err.message); } finally { checking = false; }
    }, 4000);
    return () => { active = false; clearInterval(timer); };
  }, [checkout, username, reload]);
  const [selectedAmount, setSelectedAmount] = useState(100);
  const [customAmount, setCustomAmount] = useState("");
  const [supporterName, setSupporterName] = useState("");
  const [message, setMessage] = useState("");
  const [phone, setPhone] = useState("");

  const finalAmount = checkout?.payload?.amount || customAmount || selectedAmount;

  const handleSupport = async (event) => {
    event.preventDefault(); setBusy(true); setNotice("");
    const storageKey = "fk254_checkout_" + username;
    let draft = checkout;
    if (!draft) {
      draft = { requestKey: requestId(), checkoutToken: requestId() + requestId(),
        payload: { amount: Number(finalAmount), supporterName, message, phone, anonymous } };
      setCheckout(draft);
      sessionStorage.setItem(storageKey, JSON.stringify(draft));
    }
    try {
      const result = await api("/api/creators/" + username + "/tips", {
        method: "POST", headers: { "X-Checkout-Token": draft.checkoutToken },
        body: JSON.stringify({ ...draft.payload, requestKey: draft.requestKey }) });
      const next = { ...draft, ...result };
      setCheckout(next); sessionStorage.setItem(storageKey, JSON.stringify(next));
    } catch (err) {
      setNotice(err.message);
      if (err.status && err.status < 500) {
        setCheckout(null); sessionStorage.removeItem(storageKey);
      }
    } finally { setBusy(false); }
  };
  async function simulate(outcome) {
    setBusy(true); setNotice("");
    try {
      const result = await api("/api/tips/" + checkout.tip.id + "/simulate", { method: "POST",
        headers: { "X-Checkout-Token": checkout.checkoutToken }, body: JSON.stringify({ outcome }) });
      const next = { ...checkout, tip: result.tip };
      setCheckout(next); sessionStorage.setItem("fk254_checkout_" + username, JSON.stringify(next)); reload();
    } catch (err) { setNotice(err.message); } finally { setBusy(false); }
  }
  const profileLink = (config?.shareOrigin || location.origin) + "/u/" + username;
  async function share() {
    try {
      await navigator.clipboard.writeText(profileLink);
      setNotice("Profile link copied.");
    } catch { setNotice(profileLink); }
  }
  if (loading && !data) return <main className="creator-profile-page"><p role="status">Loading creator…</p></main>;
  if (error || !creator) return <main className="creator-profile-page"><p role="alert">{error || "Creator not found."}</p></main>;

  return (
    <main className="creator-profile-page">
      <section className="creator-profile-hero">
        <div className="creator-profile-inner">
          <div className="creator-profile-main">
            <div className="creator-profile-avatar">
              {creator.avatar ? <img src={creator.avatar} alt="" width="96" height="96" style={{ borderRadius: "50%", objectFit: "cover" }} /> : creator.initials}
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
              </p>{creator.website && <a href={creator.website} target="_blank" rel="noopener noreferrer">Website</a>}{creator.instagram && <a href={`https://www.instagram.com/${creator.instagram.replace(/^@/, "")}`} target="_blank" rel="noopener noreferrer">Instagram</a>}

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
            <button type="button" onClick={share}>
              <Share2 size={18} />
              Share
            </button>

            <button type="button" onClick={() => setShowQR(v => !v)}>
              <QrCode size={18} />
              QR Code
            </button>
          </div>
        </div>
      </section>

      {config?.paymentMode === "daraja-sandbox" && <p className="tools-notice" role="status">Daraja sandbox test environment. No real money moves.</p>}
      {showQR && <ProfileQR username={username} displayName={creator.name} />}<p role="status">{notice}</p><section className="support-section">
        <div className="support-page-grid">
          <div className="support-copy">
            <span className="support-eyebrow">
              <Heart size={15} />
              {t("Support this creator", "Changia mbunifu huyu")}
            </span>

            <h2>
              Fanyia {creator.name.split(" ")[0]} ile kitu.
            </h2>

            <p>
              Your support helps {creator.name.split(" ")[0]} keep
              creating and sharing more with the community.
            </p>

            <div className="support-points">
              {data.tips.map(tip => <div key={tip.id}><p><strong>{tip.supporterName}</strong> · KES {tip.amount}<br />{tip.message}</p></div>)}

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
                <span>{t("Support amount", "Kiasi cha mchango")}</span>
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
                  disabled={busy || !!checkout}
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

                <input disabled={busy || !!checkout}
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

              <input disabled={busy || !!checkout}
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

              <textarea disabled={busy || !!checkout}
                rows="3"
                placeholder={`Say something nice to ${creator.name.split(" ")[0]}`}
                value={message}
                onChange={(event) =>
                  setMessage(event.target.value)
                }
              />
            </div>

            <div className="support-field">
              <label>{t("M-Pesa phone number", "Nambari ya M-Pesa")}</label>

              <input disabled={busy || !!checkout}
                type="tel"
                placeholder="07XX XXX XXX"
                value={phone}
                onChange={(event) =>
                  setPhone(event.target.value)
                }
                required
              />
            </div>

            <label><input disabled={busy || !!checkout} type="checkbox" checked={anonymous} onChange={e => setAnonymous(e.target.checked)} /> {t("Keep my name anonymous", "Ficha jina langu")}</label>
            {checkout?.tip && <div className="workflow-message" role="status">
              <strong>{checkout.tip.status === "paid" ? "Payment confirmed" : checkout.tip.status === "failed" ? "Payment failed or cancelled" : checkout.tip.status === "review" ? "Payment needs review — do not pay again" : "Payment pending"}</strong>
              <p>KES {checkout.tip.amount} · {checkout.paymentMode === "simulation" ? "Local simulation — no money moves." : "Approve the M-Pesa prompt. Confirmation may take a moment."}</p>
              {checkout.paymentMode === "simulation" && checkout.tip.status === "pending" && <><button type="button" disabled={busy} onClick={() => simulate("paid")}>Simulate success</button><button type="button" disabled={busy} onClick={() => simulate("failed")}>Simulate cancellation</button></>}
              {checkout.notice && <p>{checkout.notice}</p>}<p className="checkout-reference">Checkout ID: {checkout.tip.id}</p><p className="checkout-status-help">{checkout.tip.status === "paid" ? "Your contribution is confirmed. Thank you for supporting this creator." : checkout.tip.status === "failed" ? "This checkout was not confirmed. If your phone shows a debit, contact support before trying again." : "Keep this reference. If your phone shows a debit, do not pay again while confirmation is pending."} <Link to="/faq#contact">Get payment help</Link></p>{["paid","failed"].includes(checkout.tip.status) && <button type="button" onClick={() => { setCheckout(null); sessionStorage.removeItem("fk254_checkout_" + username); }}>Make another contribution</button>}
            </div>}
            <button
              disabled={busy || !!checkout?.tip || config?.paymentMode === "disabled" || !config}
              type="submit"
              className="support-pay-button"
            >
              {busy ? "Please wait…" : checkout && !checkout.tip ? "Retry checkout safely" : config?.paymentMode === "simulation" ? `Test KES ${finalAmount || 0} payment` : `Pay KES ${finalAmount || 0} with M-Pesa`}
            </button>

            <p className="support-payment-note">By contributing, you accept the <Link to="/terms">terms</Link> and <Link to="/privacy">privacy notice</Link>. </p><p className="support-payment-note">{config?.platformFeeBps > 0 && `A ${config.platformFeeBps / 100}% platform fee is deducted from creator earnings. `}
              {config?.paymentMode === "simulation" ? "Simulation mode. No M-Pesa prompt or real charge." : config?.paymentMode === "disabled" ? "Payments are not enabled yet." : "You’ll receive an M-Pesa prompt on your phone."}
            </p>
          </form>
        </div>
      </section>
    </main>
  );
}