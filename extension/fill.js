/*
 * JobMatch : remplissage d'un formulaire de candidature.
 * Injecté dans la page UNIQUEMENT quand l'utilisateur clique dans le popup (permission activeTab).
 * Remplit les champs reconnus, joint les PDF, surligne ce qui a été rempli. Ne soumet JAMAIS le formulaire.
 */
(() => {
  const norm = (s) =>
    (s || "").toString().normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[_\-*:]+/g, " ").replace(/\s+/g, " ").trim();

  /** Texte qui décrit un champ : name, id, placeholder, aria-label, autocomplete et libellé visible. */
  function describe(el) {
    const parts = [el.name, el.id, el.placeholder, el.getAttribute("aria-label"), el.getAttribute("autocomplete"),
      el.getAttribute("data-qa"), el.getAttribute("data-testid")];
    if (el.id) {
      const lab = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (lab) parts.push(lab.textContent);
    }
    const wrap = el.closest("label");
    if (wrap) parts.push(wrap.textContent);
    const labelledBy = el.getAttribute("aria-labelledby");
    if (labelledBy) labelledBy.split(/\s+/).forEach((id) => parts.push(document.getElementById(id)?.textContent));
    // Formulaire sans <label> : texte du bloc parent, seulement s'il ne contient que ce champ
    // (sinon on mélangerait les libellés des champs voisins).
    const hasLabel = parts.slice(2).some((x) => x && x.trim()) || el.placeholder;
    const block = el.closest("div, li, p, fieldset, td");
    if (!hasLabel && block && block.textContent.length < 300 && block.querySelectorAll("input, textarea, select").length === 1) {
      parts.push(block.textContent);
    }
    return norm(parts.filter(Boolean).join(" | "));
  }

  /** Affecte une valeur pour que React, Vue ou Angular voient le changement. */
  function setValue(el, value) {
    const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype
      : el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, "value").set.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    el.dispatchEvent(new Event("blur", { bubbles: true }));
  }

  function mark(el) {
    el.style.outline = "2px solid #3446C8";
    el.style.outlineOffset = "1px";
    el.dataset.jobmatchFilled = "1";
  }

  function tokens(s) {
    return new Set(norm(s).split(" ").filter((w) => w.length > 3));
  }
  function similarity(a, b) {
    const A = tokens(a), B = tokens(b);
    if (!A.size || !B.size) return 0;
    let common = 0;
    A.forEach((w) => B.has(w) && common++);
    return common / Math.min(A.size, B.size);
  }

  /** Règles de reconnaissance, dans l'ordre (la première qui correspond gagne). */
  function rulesFor(d) {
    const p = d.profile;
    const fullName = [p.first_name, p.last_name].filter(Boolean).join(" ");
    return [
      { test: (t, el) => el.type === "email" || /\b(e ?mail|courriel)\b/.test(t), value: p.email },
      { test: (t, el) => el.type === "tel" || /\b(phone|telephone|tel|mobile|gsm|portable)\b/.test(t), value: p.phone },
      { test: (t) => /linkedin/.test(t), value: p.linkedin_url },
      { test: (t) => /(github|portfolio|website|site web|site internet|personal url)/.test(t), value: p.portfolio_url },
      { test: (t) => /(full ?name|nom complet|nom et prenom|prenom et nom|your name)/.test(t), value: fullName },
      { test: (t) => /(first ?name|given name|prenom|fname)/.test(t), value: p.first_name },
      { test: (t) => /(last ?name|family name|surname|lname|nom de famille|\bnom\b)/.test(t), value: p.last_name },
      { test: (t) => /\bname\b/.test(t), value: fullName },
      { test: (t) => /(\bcity\b|ville|localite|town)/.test(t), value: p.city },
      { test: (t) => /(country|\bpays\b)/.test(t), value: p.country },
      { test: (t) => /(years? of experience|annees? d ?experience|experience \(annees?\))/.test(t), value: d.years ? String(Math.round(d.years)) : "" },
      { test: (t) => /(current (job )?title|headline|poste actuel|titre professionnel)/.test(t), value: d.headline || p.headline },
      { test: (t) => /(current company|entreprise actuelle|employeur actuel)/.test(t), value: d.currentCompany },
      { test: (t) => /(school|university|universite|ecole|etablissement)/.test(t), value: d.school },
      { test: (t) => /(degree|diplome)/.test(t), value: d.degree },
    ];
  }

  async function attach(input, pdf) {
    const bytes = Uint8Array.from(atob(pdf.base64), (c) => c.charCodeAt(0));
    const file = new File([bytes], pdf.filename, { type: "application/pdf" });
    const dt = new DataTransfer();
    dt.items.add(file);
    input.files = dt.files;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function banner(text) {
    document.getElementById("jobmatch-banner")?.remove();
    const b = document.createElement("div");
    b.id = "jobmatch-banner";
    b.setAttribute("role", "status");
    b.style.cssText = "position:fixed;z-index:2147483647;right:16px;bottom:16px;max-width:340px;padding:12px 16px;" +
      "border-radius:8px;background:#171B2C;color:#fff;font:14px/1.45 system-ui,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.25)";
    b.textContent = text;
    const close = document.createElement("button");
    close.textContent = "OK";
    close.style.cssText = "margin-left:12px;padding:2px 10px;border-radius:6px;border:0;background:#F2B632;color:#171B2C;font-weight:600;cursor:pointer";
    close.onclick = () => b.remove();
    b.appendChild(close);
    document.body.appendChild(b);
  }

  window.__jobmatchFill = async function (data) {
    const report = { filled: [], attached: [], skipped: [], answered: 0 };
    const rules = rulesFor(data);
    const fields = [...document.querySelectorAll("input, textarea, select")].filter((el) => {
      if (el.disabled || el.readOnly) return false;
      if (el instanceof HTMLInputElement && ["hidden", "password", "submit", "button", "checkbox", "radio", "search", "reset", "image"].includes(el.type)) return false;
      const r = el.getBoundingClientRect();
      return el.type === "file" || (r.width > 0 && r.height > 0);
    });

    const fileInputs = fields.filter((el) => el.type === "file");
    for (const el of fileInputs) {
      const t = describe(el);
      const wantsLetter = /(cover|lettre|motivation)/.test(t);
      const pdf = wantsLetter ? data.letterPdf : data.cvPdf;
      if (pdf && (wantsLetter || /(cv|resume|curriculum)/.test(t) || fileInputs.length === 1)) {
        try {
          await attach(el, pdf);
          mark(el.closest("div") || el);
          report.attached.push(pdf.filename);
        } catch (e) {
          report.skipped.push("fichier : " + (e && e.message));
        }
      }
    }

    for (const el of fields) {
      if (el.type === "file" || (el.value && el.value.trim())) continue;
      const t = describe(el);
      let value = "";
      if (el instanceof HTMLTextAreaElement) {
        // 1) question du formulaire proche d'une question préparée dans le dossier
        const best = (data.answers || []).map((a) => ({ a, s: similarity(t, a.question) })).sort((x, y) => y.s - x.s)[0];
        if (best && best.s >= 0.5 && best.a.answer) { value = best.a.answer; report.answered++; }
        else if (/(cover|motivation|lettre|why|pourquoi|message)/.test(t)) value = data.letter || "";
        else if (/(about|summary|resume|presentation|profil|introduce)/.test(t)) value = data.summary || "";
      } else {
        const rule = rules.find((r) => r.test(t, el));
        value = rule ? rule.value || "" : "";
      }
      if (!value) continue;
      if (el instanceof HTMLSelectElement) {
        const opt = [...el.options].find((o) => norm(o.text) === norm(value) || norm(o.value) === norm(value))
          || [...el.options].find((o) => norm(o.text).includes(norm(value)));
        if (!opt) continue;
        value = opt.value;
      }
      setValue(el, value);
      mark(el);
      report.filled.push(t.split(" | ")[0] || el.name || el.id);
    }

    report.requiredEmpty = fields.filter((el) => el.required && !el.value && el.type !== "file").length;
    banner(`JobMatch a pré-rempli ${report.filled.length} champ(s)` +
      (report.attached.length ? ` et joint ${report.attached.length} fichier(s)` : "") +
      ". Vérifie tout, puis envoie toi-même.");
    return report;
  };
})();
