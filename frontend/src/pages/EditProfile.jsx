import { api } from "../api";
import { useAuth } from "../Auth";
import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  Check,
  Globe,
  MapPin,
  Save,
} from "lucide-react";

export default function EditProfile() {
  const { user, setUser } = useAuth();
  const [form, setForm] = useState({ ...user, name: user.displayName });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const [saved, setSaved] = useState(false);

  const handleChange = (event) => {
    const { name, value } = event.target;

    setForm((current) => ({
      ...current,
      [name]: value,
    }));

    setSaved(false);
  };

  async function uploadPhoto(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    setBusy(true); setError(""); setSaved(false);
    let bitmap;
    try {
      if (file.size > 10000000 || !["image/jpeg","image/png","image/webp"].includes(file.type)) throw new Error("Choose a JPEG, PNG or WebP photo smaller than 10 MB.");
      bitmap = await createImageBitmap(file);
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 512;
      const context = canvas.getContext("2d");
      context.fillStyle = "#fff"; context.fillRect(0,0,512,512);
      const side = Math.min(bitmap.width,bitmap.height);
      context.drawImage(bitmap,(bitmap.width-side)/2,(bitmap.height-side)/2,side,side,0,0,512,512);
      const data = canvas.toDataURL("image/jpeg",0.85).split(",")[1];
      const result = await api("/api/me/avatar", { method: "POST", body: JSON.stringify({ data }) });
      setForm(current => ({ ...current, avatar: result.avatar }));
      setUser(current => ({ ...current, avatar: result.avatar }));
    } catch (err) { setError(err.message); } finally { bitmap?.close(); setBusy(false); event.target.value = ""; }
  }

  const handleSubmit = async (event) => {
    event.preventDefault(); setError(""); setSaved(false); setBusy(true);
    try {
      const { user: updated } = await api("/api/me", { method: "PUT",
        body: JSON.stringify({ ...form, displayName: form.name }) });
      setUser(updated); setSaved(true);
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  };

  return (
    <main className="profile-edit-page">
      <section className="dashboard-subpage-hero">
        <div className="dashboard-container">
          <Link to="/dashboard" className="dashboard-back-link">
            <ArrowLeft size={16} />
            Dashboard
          </Link>

          <div className="dashboard-subpage-heading">
            <div>
              <span>Creator profile</span>
              <h1>Edit your page.</h1>
              <p>
                Control what supporters see when they visit your creator page.
              </p>
            </div>

            <Link to={`/u/${user.username}`} className="view-public-btn">
              View public page
            </Link>
          </div>
        </div>
      </section>

      <section className="profile-edit-content">
        <div className="dashboard-container profile-edit-grid">
          <form className="profile-form-card" onSubmit={handleSubmit}>
            <div className="form-section-heading">
              <div>
                <span>Profile details</span>
                <h2>Tell people about yourself</h2>
              </div>
            </div>

            <div className="profile-photo-row">
              <div className="profile-photo-preview">{form.avatar ? <img className="photo-preview" src={form.avatar} alt="Your profile" /> : user.displayName.slice(0,2)}</div>

              <div>
                <label className="profile-upload-label">Upload your photo<input type="file" accept="image/jpeg,image/png,image/webp" onChange={uploadPhoto} disabled={busy} /></label><small>JPEG, PNG or WebP. We crop your photo to a square.</small>
              </div>
            </div>

            <div className="profile-form-grid">
              <div className="profile-field">
                <label>Display name</label>

                <div className="profile-input-wrap">
  <Globe size={17} />

  <input
    name="name"
    value={form.name}
    onChange={handleChange}
    placeholder="Your display name"
  />
</div>
              </div>

              <div className="profile-field">
                <label>Username</label>

                <div className="profile-input-prefix">
                  <span>@</span>

                  <input
                    name="username"
                    value={form.username}
                    onChange={handleChange}
                    required
                  />
                </div>
              </div>
            </div>

            <div className="profile-form-grid">
              <div className="profile-field">
                <label>Creator category</label>

                <select
                  name="category"
                  value={form.category}
                  onChange={handleChange}
                >
                  <option>Content Creator</option>
                  <option>Musician</option>
                  <option>Artist</option>
                  <option>Photographer</option>
                  <option>Videographer</option>
                  <option>Podcaster</option>
                  <option>Writer</option>
                  <option>Developer</option>
                  <option>Other</option>
                </select>
              </div>

              <div className="profile-field">
                <label>Location</label>

                <div className="profile-input-wrap">
                  <MapPin size={17} />

                  <input
                    name="location"
                    value={form.location}
                    onChange={handleChange}
                    placeholder="Nairobi"
                  />
                </div>
              </div>
            </div>

            <div className="profile-field">
              <label>Bio</label>

              <textarea
                name="bio"
                rows="5"
                maxLength="220"
                value={form.bio}
                onChange={handleChange}
              />

              <span className="character-count">
                {form.bio.length}/220
              </span>
            </div>

            <div className="profile-field">
              <label>Website</label>

              <div className="profile-input-wrap">
                <Globe size={17} />

                <input
                  name="website"
                  value={form.website}
                  onChange={handleChange}
                  placeholder="https://yourwebsite.com"
                />
              </div>
            </div>

            <div className="profile-field">
              <label>Instagram</label>

              <div className="profile-input-wrap">
                <Globe size={17} />

                <input
                  name="instagram"
                  value={form.instagram}
                  onChange={handleChange}
                  placeholder="@username"
                />
              </div>
            </div>

            <div className="profile-form-footer">{error && <p role="alert">{error}</p>}
              {saved && (
                <span className="profile-saved">
                  <Check size={15} />
                  Changes saved
                </span>
              )}

              <button disabled={busy} type="submit" className="save-profile-btn">
                <Save size={17} />
                Save changes
              </button>
            </div>
          </form>

          <aside className="profile-preview-card">
            <span className="preview-label">Live preview</span>

            <div className="preview-avatar">{form.avatar ? <img className="photo-preview" src={form.avatar} alt="" /> : form.name.slice(0,2)}</div>

            <span className="preview-category">
              {form.category}
            </span>

            <h3>{form.name || "Your name"}</h3>

            <strong>@{form.username || "username"}</strong>

            <p className="preview-location">
              <MapPin size={14} />
              {form.location || "Kenya"}, Kenya
            </p>

            <p className="preview-bio">
              {form.bio || "Your creator bio will appear here."}
            </p>

            <button type="button">
              Fanyia {form.name?.split(" ")[0] || "creator"} ile kitu
            </button>
          </aside>
        </div>
      </section>
    </main>
  );
}