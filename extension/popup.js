/* Popup de l'extension : connexion à l'API locale, choix du dossier, injection du remplissage à la demande. */
const $ = (id) => document.getElementById(id);
const store = chrome.storage.local;
let apiUrl = "http://localhost:8000";
let token = null;

function showError(msg) {
  $("error").textContent = msg;
  $("error").hidden = !msg;
}

async function api(path, { method = "GET", json, raw } = {}) {
  let res;
  try {
    res = await fetch(`${apiUrl}/api${path}`, {
      method,
      headers: { ...(json ? { "Content-Type": "application/json" } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: json ? JSON.stringify(json) : undefined,
    });
  } catch {
    throw new Error("Impossible de joindre JobMatch. Lance l'application (demarrer.bat) puis réessaie.");
  }
  if (res.status === 401 && token) {
    await logout();
    throw new Error("Session expirée : reconnecte-toi.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : `Erreur ${res.status}`);
  }
  return raw ? res : res.json();
}

async function pdfOf(path) {
  try {
    const res = await api(path, { raw: true });
    const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") || "")?.[1] || "document.pdf";
    const buf = new Uint8Array(await res.arrayBuffer());
    let bin = "";
    for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode(...buf.subarray(i, i + 0x8000));
    return { filename: name, base64: btoa(bin) };
  } catch {
    return null; // pas encore généré : on remplit quand même le reste
  }
}

async function logout() {
  token = null;
  await store.remove("token");
  render();
}

function sameSite(a, b) {
  try { return new URL(a).hostname.replace(/^www\./, "") === new URL(b).hostname.replace(/^www\./, ""); } catch { return false; }
}

async function render() {
  showError("");
  $("login").hidden = Boolean(token);
  $("main").hidden = !token;
  $("logout").hidden = !token;
  if (!token) return;
  try {
    const [me, apps, [tab]] = await Promise.all([api("/auth/me"), api("/applications"),
      chrome.tabs.query({ active: true, currentWindow: true })]);
    $("hello").textContent = `Connecté : ${me.full_name || me.email}`;
    const select = $("application");
    select.innerHTML = "";
    select.append(new Option("Profil seulement (sans dossier)", ""));
    const open = apps.filter((a) => !["rejected", "withdrawn"].includes(a.status));
    open.forEach((a) => select.append(new Option(`${a.job.title}${a.job.company ? " – " + a.job.company : ""}`, a.id)));
    // Pré-sélection : le dossier dont l'offre est sur le même site que l'onglet ouvert
    const match = tab?.url && open.find((a) => a.job.url && sameSite(a.job.url, tab.url));
    const saved = (await store.get("lastApplication")).lastApplication;
    select.value = match ? String(match.id) : saved && open.some((a) => String(a.id) === saved) ? saved : "";
    $("match-hint").hidden = !match;
    $("match-hint").textContent = match ? "Dossier trouvé pour ce site." : "";
  } catch (e) {
    showError(e.message);
  }
}

$("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  try {
    const out = await api("/auth/login", { method: "POST", json: { email: f.get("email"), password: f.get("password") } });
    token = out.access_token;
    await store.set({ token });
    render();
  } catch (err) {
    showError(err.message);
  }
});

$("logout").addEventListener("click", logout);

$("fill").addEventListener("click", async () => {
  const btn = $("fill");
  btn.disabled = true;
  btn.textContent = "Préparation…";
  showError("");
  try {
    const appId = $("application").value;
    await store.set({ lastApplication: appId });
    const fp = await api("/profile");
    const app = appId ? await api(`/applications/${appId}`) : null;
    const latest = fp.experiences.find((e) => e.current) || fp.experiences[0];
    const edu = fp.education[0];
    const data = {
      profile: fp.profile,
      years: fp.years_of_experience,
      headline: app?.tailored_cv?.headline,
      summary: app?.tailored_cv?.summary || fp.profile.summary,
      currentCompany: latest?.company || "",
      school: edu?.school || "",
      degree: [edu?.degree, edu?.field].filter(Boolean).join(" "),
      letter: app?.cover_letter || "",
      answers: app?.answers || [],
      cvPdf: app ? await pdfOf(`/applications/${appId}/cv.pdf`) : null,
      letterPdf: app ? await pdfOf(`/applications/${appId}/letter.pdf`) : null,
    };
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab?.id || !/^https?:/.test(tab.url || "")) throw new Error("Ouvre d'abord la page du formulaire de candidature.");
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["fill.js"] });
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id }, func: (d) => window.__jobmatchFill(d), args: [data],
    });
    const r = $("report");
    r.hidden = false;
    r.innerHTML = "";
    const title = document.createElement("strong");
    title.textContent = result.filled.length || result.attached.length
      ? `${result.filled.length} champ(s) rempli(s), ${result.attached.length} fichier(s) joint(s)`
      : "Aucun champ reconnu sur cette page.";
    r.append(title);
    const ul = document.createElement("ul");
    if (result.answered) ul.append(Object.assign(document.createElement("li"), { textContent: `${result.answered} réponse(s) aux questions du formulaire` }));
    if (result.requiredEmpty) ul.append(Object.assign(document.createElement("li"), { textContent: `${result.requiredEmpty} champ(s) obligatoire(s) à compléter à la main` }));
    if (!result.filled.length) ul.append(Object.assign(document.createElement("li"), { textContent: "Si le formulaire est dans un cadre intégré, ouvre-le dans son propre onglet." }));
    if (ul.children.length) r.append(ul);
    $("sent").hidden = !appId;
  } catch (e) {
    showError(e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Pré-remplir le formulaire de cette page";
  }
});

$("sent").addEventListener("click", async () => {
  try {
    await api(`/applications/${$("application").value}/mark-sent?via=extension`, { method: "POST" });
    $("sent").textContent = "Candidature marquée comme envoyée ✓";
    $("sent").disabled = true;
  } catch (e) {
    showError(e.message);
  }
});

$("api-url").addEventListener("change", async (e) => {
  apiUrl = e.target.value.replace(/\/+$/, "") || "http://localhost:8000";
  await store.set({ apiUrl });
  render();
});

(async () => {
  const saved = await store.get(["token", "apiUrl"]);
  token = saved.token || null;
  apiUrl = saved.apiUrl || apiUrl;
  $("api-url").value = apiUrl;
  render();
})();
