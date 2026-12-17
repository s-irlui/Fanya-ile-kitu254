import { useProfileLink } from "../../api";
import { useEffect, useState } from "react";
import QRCode from "qrcode";
export default function ProfileQR({ username, displayName }) {
  const [url, setUrl] = useState("");
  const [poster, setPoster] = useState("");
  const [error, setError] = useState("");
  const { link, error: linkError } = useProfileLink(username);
  useEffect(() => {
    if (!link) return;
    let active = true;
    setError(""); setPoster(""); setUrl("");
    async function generate() {
      const qr = await QRCode.toDataURL(link, { width: 720, margin: 4, errorCorrectionLevel: "M" });
      if (!active) return;
      setUrl(qr);
      const image = new Image();
      image.src = qr;
      await image.decode();
      if (!active) return;
      const canvas = document.createElement("canvas");
      canvas.width = 1000; canvas.height = 1400;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#f6faf5"; ctx.fillRect(0, 0, 1000, 1400);
      ctx.fillStyle = "#116c46"; ctx.fillRect(0, 0, 1000, 24);
      ctx.textAlign = "center";
      ctx.font = "bold 27px sans-serif"; ctx.fillText("FANYA ILE KITU254", 500, 120);
      ctx.fillStyle = "#142b20"; ctx.font = "bold 48px sans-serif";
      ctx.fillText("Support " + (displayName || "@" + username), 500, 225, 900);
      ctx.font = "28px sans-serif"; ctx.fillText("Scan. Changia. Keep creativity going.", 500, 285, 900);
      ctx.drawImage(image, 140, 340, 720, 720);
      ctx.font = "bold 29px sans-serif"; ctx.fillText("@" + username, 500, 1130, 900);
      ctx.font = "22px sans-serif"; ctx.fillText(link, 500, 1195, 900);
      ctx.fillText("Contribute with M-Pesa. No supporter account needed.", 500, 1280, 900);
      if (active) setPoster(canvas.toDataURL("image/png"));
    }
    generate().catch(() => { if (active) setError("Could not generate your QR artwork. Please try again."); });
    return () => { active = false; };
  }, [link, username, displayName]);
  async function share() {
    try {
      if (navigator.share) await navigator.share({ title: "Support " + (displayName || username), text: "Fanyia ile kitu. Support my work:", url: link });
      else { await navigator.clipboard.writeText(link); setError("Profile link copied."); }
    } catch (err) { if (err.name !== "AbortError") setError("Could not share automatically. Copy the link below."); }
  }
  return <div className="profile-qr">{!link && <p role="status">{linkError || "Preparing share link…"}</p>}{error && <p role="status">{error}</p>}{url && <>
    <img src={url} width="240" height="240" alt={"QR code linking to " + link} />
    <div className="qr-actions"><a href={url} download={username + "-qr.png"}>Download QR</a>{poster && <a href={poster} download={username + "-poster.png"}>Download event poster</a>}<button type="button" onClick={share}>Share page</button><a href={"https://wa.me/?text=" + encodeURIComponent("Support my work on Fanya ile kitu254: " + link)} target="_blank" rel="noopener noreferrer">WhatsApp</a></div>
  </>}<p>{link}</p></div>;
}
