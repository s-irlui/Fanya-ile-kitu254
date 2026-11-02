import { useEffect, useState } from "react";
import QRCode from "qrcode";
export default function ProfileQR({ username }) {
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const link = location.origin + "/u/" + username;
  useEffect(() => {
    let active = true;
    QRCode.toDataURL(link, { width: 240, margin: 4, errorCorrectionLevel: "M" })
      .then(value => { if (active) setUrl(value); })
      .catch(() => { if (active) setError("Could not generate your QR code."); });
    return () => { active = false; };
  }, [link]);
  return <div className="profile-qr">{error && <p role="alert">{error}</p>}{url && <>
    <img src={url} width="240" height="240" alt={"QR code linking to " + link} />
    <a href={url} download={username + "-fanya254.png"}>Download QR code</a>
  </>}<p>{link}</p></div>;
}
