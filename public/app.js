const SODA_PRICE = 50;
const amounts = [1, 2, 3, 4, 5, 10];
const state = { token: localStorage.getItem("fk254_token") || "", user: null, route: location.pathname };
const app = document.querySelector("#app");

window.addEventListener("popstate", () => { state.route = location.pathname; render(); });

function go(path) { history.pushState({}, "", path); state.route = path; render(); }

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  const response = await fetch(path, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Request failed.");
  return data;
}

function shell(content) {
  app.innerHTML = `
    <div class="stripe"></div>
    <header class="topbar">
      <button class="brand link-button" data-go="/"><span class="mark">254</span><span>Fanya ile kitu254</span></button>
      <nav class="nav">
        <button data-go="/explore">Explore</button>
        <button data-go="/faq">FAQ</button>
        ${state.user ? `<button data-go="/dashboard">Dashboard</button><button id="logout">Logout</button>` : `<button data-go="/login">Log In</button><button class="primary" data-go="/signup">Sign Up</button>`}
      </nav>
    </header>
    ${content}
    <footer class="footer"><strong>Fanya ile kitu254</strong><p>Kenyan creator support. One kitu is KES 50. M-Pesa checkout is sandboxed for local development.</p></footer>`;
  bindNav();
}

function bindNav() {
  document.querySelectorAll("[data-go]").forEach((button) => button.addEventListener("click", () => go(button.dataset.go)));
  const logout = document.querySelector("#logout");
  if (logout) logout.addEventListener("click", async () => {
    try { await api("/api/auth/logout", { method: "POST", body: "{}" }); } catch {}
    state.token = ""; state.user = null; localStorage.removeItem("fk254_token"); go("/");
  });
}

function avatar(user) {
  if (user.avatar) return `<span class="avatar"><img src="${escapeHtml(user.avatar)}" alt=""></span>`;
  return `<span class="avatar">${escapeHtml((user.displayName || user.username || "F").slice(0, 1).toUpperCase())}</span>`;
}
function money(value) { return `KES ${Number(value || 0).toLocaleString("en-KE")}`; }
function escapeHtml(value) { return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char])); }

function home() {
  shell(`<main>
    <section class="hero"><div><h1>Fanya ile kitu for Kenyan creators.</h1><p>Fans can appreciate DJs, musicians, podcasters, writers, streamers, and performers by sending quick KES 50 support bundles through a clean M-Pesa-style flow.</p><div class="actions"><button class="primary" data-go="/signup">Start Receiving Support</button><button class="ghost" data-go="/explore">Explore Creators</button></div></div>
    <div class="hero-card"><div class="profile-head">${avatar({ displayName: "Amani" })}<div><h3>Support Amani</h3><p class="muted">@amani</p></div></div><div class="amount-grid">${amounts.map((sodas) => `<button class="amount ${sodas === 3 ? "active" : ""}"><span>${sodas} ${sodas === 1 ? "Kitu" : "Vitu"}</span><strong>${money(sodas * SODA_PRICE)}</strong></button>`).join("")}</div></div></section>
    <section class="section"><h2>Built for the way creators actually share.</h2><div class="steps"><div class="panel"><h3>Create your page</h3><p class="muted">Claim a username, add your creator story, and connect your M-Pesa number.</p></div><div class="panel"><h3>Share your link</h3><p class="muted">Use your public page or QR panel at gigs, streams, events, and social posts.</p></div><div class="panel"><h3>Track support</h3><p class="muted">See paid tips, messages, totals, and withdrawal readiness from the dashboard.</p></div></div></section>
  </main>`);
}

function authPage(mode) {
  const isSignup = mode === "signup";
  shell(`<main class="auth-wrap"><section class="auth-card"><h1>${isSignup ? "Create Your Account" : "Welcome Back"}</h1><p class="muted">${isSignup ? "Start receiving support from your people." : "Log in to manage your creator page."}</p><form class="form" id="authForm">${isSignup ? `<label>Display Name<input name="displayName" required placeholder="Your creator name"></label><label>Username<input name="username" required placeholder="yourname"></label><label>M-Pesa Phone<input name="phone" required placeholder="0712345678"></label>` : ""}<label>Email<input name="email" type="email" required placeholder="you@example.com"></label><label>Password<input name="password" type="password" required placeholder="Password1!"></label><button class="primary" type="submit">${isSignup ? "Create Account" : "Log In"}</button><div id="formMsg"></div></form><p>${isSignup ? "Already have an account?" : "New here?"} <button class="link-button" data-go="${isSignup ? "/login" : "/signup"}">${isSignup ? "Log in" : "Sign up"}</button></p></section></main>`);
  document.querySelector("#authForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget).entries());
    const msg = document.querySelector("#formMsg"); msg.innerHTML = "";
    try { const data = await api(`/api/auth/${isSignup ? "signup" : "login"}`, { method: "POST", body: JSON.stringify(form) }); state.token = data.token; state.user = data.user; localStorage.setItem("fk254_token", data.token); go("/dashboard"); }
    catch (error) { msg.innerHTML = `<div class="error">${escapeHtml(error.message)}</div>`; }
  });
}

async function explore() {
  shell(`<main class="section"><h2>Explore Creators</h2><p class="muted">Loading creators...</p></main>`);
  try {
    const { creators } = await api("/api/creators");
    shell(`<main class="section"><h2>Explore Creators</h2><div class="creator-grid">${creators.map((creator) => `<article class="creator-card"><div class="profile-head">${avatar(creator)}<div><h3>${escapeHtml(creator.displayName)}</h3><p class="muted">@${escapeHtml(creator.username)} · ${escapeHtml(creator.category)}</p></div></div><p>${escapeHtml(creator.bio || "Kenyan creator ready to receive support.")}</p><strong>${money(creator.stats.total)} raised</strong><button class="secondary" data-go="/u/${escapeHtml(creator.username)}">Support Creator</button></article>`).join("")}</div></main>`);
  } catch (error) { shell(`<main class="section"><h2>Explore Creators</h2><div class="error">${escapeHtml(error.message)}</div></main>`); }
}

async function creatorPage(username) {
  shell(`<main class="profile-wrap"><section class="panel">Loading creator...</section></main>`);
  try {
    const data = await api(`/api/creators/${username}`); const c = data.creator;
    shell(`<main class="profile-wrap"><section class="profile-page"><div class="panel"><div class="profile-head">${avatar(c)}<div><h1>${escapeHtml(c.displayName)}</h1><p class="muted">@${escapeHtml(c.username)} · ${escapeHtml(c.location)}</p></div></div><p>${escapeHtml(c.bio || "Send support and leave a message.")}</p><div class="dashboard-grid"><div class="panel stat"><strong>${money(data.stats.total)}</strong><p class="muted">Raised</p></div><div class="panel stat"><strong>${data.stats.sodas}</strong><p class="muted">Vitu bought</p></div><div class="panel stat"><strong>${data.stats.count}</strong><p class="muted">Supporters</p></div></div><h3>Recent Support</h3><div class="tip-list">${data.tips.length ? data.tips.map(renderTip).join("") : `<p class="muted">No support yet. Be the first.</p>`}</div></div><div class="panel"><h2>Fanya ile kitu</h2><form id="tipForm" class="form"><label>Choose amount<select name="sodas">${amounts.map((item) => `<option value="${item}">${item} ${item === 1 ? "kitu" : "vitu"} · ${money(item * SODA_PRICE)}</option>`).join("")}</select></label><label>Your name<input name="supporterName" placeholder="Anonymous"></label><label>M-Pesa phone<input name="phone" required placeholder="0712345678"></label><label>Message<textarea name="message" placeholder="Show some love"></textarea></label><label><span><input name="anonymous" type="checkbox" value="yes" style="width:auto;min-height:auto"> Hide my name from public page</span></label><button class="primary" type="submit">Pay with M-Pesa Sandbox</button><div id="tipMsg"></div></form></div></section></main>`);
    document.querySelector("#tipForm").addEventListener("submit", async (event) => {
      event.preventDefault(); const form = Object.fromEntries(new FormData(event.currentTarget).entries()); form.anonymous = form.anonymous === "yes"; const msg = document.querySelector("#tipMsg"); msg.innerHTML = "";
      try { const result = await api(`/api/creators/${username}/tips`, { method: "POST", body: JSON.stringify(form) }); msg.innerHTML = `<div class="notice">${escapeHtml(result.checkout.text)}. ${money(result.tip.amount)} sent.</div>`; setTimeout(() => creatorPage(username), 900); }
      catch (error) { msg.innerHTML = `<div class="error">${escapeHtml(error.message)}</div>`; }
    });
  } catch (error) { shell(`<main class="profile-wrap"><section class="panel"><h2>Creator Not Found</h2><p class="muted">${escapeHtml(error.message)}</p></section></main>`); }
}

function renderTip(tip) { return `<div class="tip"><strong>${escapeHtml(tip.supporterName)}</strong> bought ${tip.sodas} ${tip.sodas === 1 ? "kitu" : "vitu"} <span class="muted">${money(tip.amount)}</span>${tip.message ? `<p>${escapeHtml(tip.message)}</p>` : ""}</div>`; }

async function dashboard() {
  if (!state.token) return authPage("login");
  shell(`<main class="section"><h2>Dashboard</h2><p class="muted">Loading dashboard...</p></main>`);
  try {
    const data = await api("/api/me"); state.user = data.user; const link = `${location.origin}/u/${data.user.username}`;
    shell(`<main class="section"><h2>Creator Dashboard</h2><div class="dashboard-grid"><div class="panel stat"><strong>${money(data.stats.total)}</strong><p class="muted">Total received</p></div><div class="panel stat"><strong>${data.stats.sodas}</strong><p class="muted">Vitu bought</p></div><div class="panel stat"><strong>${money(data.stats.withdrawable)}</strong><p class="muted">Withdrawable at KES 500+</p></div></div><div class="two-col" style="margin-top:18px"><section class="panel"><h3>Your Share Link</h3><p class="muted mini">${escapeHtml(link)}</p><div class="qr">${Array.from({ length: 81 }).map((_, i) => `<span style="opacity:${(i * 7 + data.user.username.length) % 5 === 0 ? .2 : 1}"></span>`).join("")}</div><div class="actions" style="margin-top:14px"><button class="secondary" id="copyLink">Copy Link</button><button class="ghost" data-go="/u/${escapeHtml(data.user.username)}">View Page</button></div></section><section class="panel"><h3>Edit Profile</h3><form id="profileForm" class="form"><label>Display Name<input name="displayName" value="${escapeHtml(data.user.displayName)}"></label><label>Username<input name="username" value="${escapeHtml(data.user.username)}"></label><label>M-Pesa Phone<input name="phone" value="${escapeHtml(data.user.phone)}"></label><label>Avatar URL<input name="avatar" value="${escapeHtml(data.user.avatar)}"></label><label>Category<input name="category" value="${escapeHtml(data.user.category)}"></label><label>Location<input name="location" value="${escapeHtml(data.user.location)}"></label><label>Bio<textarea name="bio">${escapeHtml(data.user.bio)}</textarea></label><button class="primary" type="submit">Save Profile</button><div id="profileMsg"></div></form></section></div><section class="panel" style="margin-top:18px"><h3>Payments</h3><div class="tip-list">${data.tips.length ? data.tips.map(renderTip).join("") : `<p class="muted">No payments yet.</p>`}</div></section></main>`);
    document.querySelector("#copyLink").addEventListener("click", async () => { await navigator.clipboard.writeText(link); document.querySelector("#copyLink").textContent = "Copied"; });
    document.querySelector("#profileForm").addEventListener("submit", async (event) => { event.preventDefault(); const msg = document.querySelector("#profileMsg"); try { const form = Object.fromEntries(new FormData(event.currentTarget).entries()); const updated = await api("/api/me", { method: "PUT", body: JSON.stringify(form) }); state.user = updated.user; msg.innerHTML = `<div class="notice">Profile saved.</div>`; } catch (error) { msg.innerHTML = `<div class="error">${escapeHtml(error.message)}</div>`; } });
  } catch { state.token = ""; localStorage.removeItem("fk254_token"); authPage("login"); }
}

function faq() { shell(`<main class="section"><h2>FAQ</h2><div class="steps"><div class="panel"><h3>What is a kitu?</h3><p class="muted">A small KES 50 support unit fans can buy for a creator.</p></div><div class="panel"><h3>Is M-Pesa live?</h3><p class="muted">This local build uses a sandbox confirmation. It is structured so a real Daraja integration can replace the simulator.</p></div><div class="panel"><h3>Who can join?</h3><p class="muted">Kenyan creators, performers, DJs, artists, streamers, writers, and community builders.</p></div></div></main>`); }

async function bootstrap() { if (state.token) { try { const data = await api("/api/me"); state.user = data.user; } catch { state.token = ""; localStorage.removeItem("fk254_token"); } } render(); }
function render() { const route = state.route; if (route === "/") return home(); if (route === "/signup") return authPage("signup"); if (route === "/login") return authPage("login"); if (route === "/explore") return explore(); if (route === "/dashboard") return dashboard(); if (route === "/faq") return faq(); const creator = route.match(/^\/u\/([a-z0-9_]+)$/); if (creator) return creatorPage(creator[1]); return shell(`<main class="section"><h2>Page Not Found</h2><button class="primary" data-go="/">Go Home</button></main>`); }
bootstrap();
