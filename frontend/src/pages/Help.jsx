import { useState } from "react";
import { Link } from "react-router-dom";
import { api, useRemote } from "../api";
import { useLanguage } from "../Language";
export default function Help() {
  const { data: config } = useRemote("/api/config");
  const { data: info } = useRemote("/api/public-info");
  const { t } = useLanguage();
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  async function contact(event) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true); setNotice("");
    try {
      const result = await api("/api/support", { method: "POST", body: JSON.stringify(Object.fromEntries(new FormData(form))) });
      setNotice(result.message + " Reference: " + result.id); form.reset();
    } catch (err) { setNotice(err.message); } finally { setBusy(false); }
  }
  const questions = [
    [t("Do supporters need an account?", "Je, wafuasi wanahitaji akaunti?"), t("No. Open a creator's link or scan their QR code, choose an amount, and enter your M-Pesa number.", "La. Fungua kiungo cha mbunifu au skani QR, chagua kiasi, kisha weka nambari yako ya M-Pesa.")],
    [t("How much can I contribute?", "Ninaweza kuchangia kiasi gani?"), t("Choose a preset amount or enter KES 10–150,000 in whole shillings.", "Chagua kiasi au weka KES 10–150,000 kwa shilingi kamili.")],
    [t("What are the fees?", "Ada ni kiasi gani?"), config ? t("The platform fee is " + (config.platformFeeBps / 100) + "% of each confirmed contribution, deducted from creator earnings and rounded to whole shillings. Provider charges may apply. The fee is shown before checkout.", "Ada ya jukwaa ni " + (config.platformFeeBps / 100) + "% ya mchango uliothibitishwa, ikikatwa kwenye mapato ya mbunifu na kukadiriwa kwa shilingi kamili. Ada za mtoa huduma zinaweza kutumika.") : "Loading current fee…"],
    [t("When can creators withdraw?", "Wabunifu wanaweza kutoa pesa lini?"), "The minimum withdrawal is KES 500. Only confirmed funds are available. Requests reserve your balance until the outcome is verified. " + (info?.payoutTiming || "")],
    [t("What if I was charged but the page says pending?", "Nifanye nini ikiwa pesa zimekatwa lakini ukurasa unasema zinasubiri?"), t("Keep your checkout reference and M-Pesa message. Contact support below. Do not pay again until the first outcome has been checked.", "Hifadhi rejeleo la malipo na ujumbe wa M-Pesa. Wasiliana nasi hapa chini. Usilipe tena hadi matokeo ya kwanza yakaguliwe.")],
    ["What does anonymous mean?", "Your name is hidden from the creator's public activity and dashboard. The platform and payment provider retain the financial records needed to process and investigate payments."],
    ["Can I request a refund?", "Send your checkout reference and explain the issue below. Refunds require review and a verified provider outcome; submitting a request does not send a refund automatically."],
    ["How do I close my account?", "Open Account & support from your dashboard. Request closure, withdraw remaining funds, and contact support to finish. Pending payments must be resolved first."]
  ];
  return <main className="tools-page"><header className="tools-heading"><span className="tools-eyebrow">HELP & PRICING</span><h1>{t("A little clarity goes a long way.", "Ufafanuzi kidogo husaidia sana.")}</h1><p>{t("Straight answers about support, fees and your money.", "Majibu kuhusu michango, ada na pesa zako.")}</p></header>
    <section className="tools-card">{questions.map(([question, answer]) => <details className="faq-item" key={question}><summary>{question}</summary><p>{answer}</p></details>)}</section>
    <section id="contact" className="tools-card"><h2>{t("Need a hand?", "Unahitaji usaidizi?")}</h2><p>Already a creator? <Link to="/dashboard/tools#support">Track your requests from your account.</Link> Supporters can use this form. Never include a password or M-Pesa PIN.</p>
      {info?.supportEmail && <p>Email: <a href={"mailto:" + info.supportEmail}>{info.supportEmail}</a></p>}
      <form className="tools-form" onSubmit={contact}><label>Your email<input type="email" name="email" autoComplete="email" required maxLength={254} /></label><label>Checkout reference (optional)<input name="reference" maxLength={100} /></label><label>How can we help?<textarea name="message" rows={4} required minLength={10} maxLength={4000} /></label><button disabled={busy}>Send request</button><p role="status">{notice}</p></form>
    </section>
  </main>;
}
