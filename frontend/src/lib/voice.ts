/*
 * Moteur vocal du navigateur, gratuit et sans clé :
 *  - synthèse (speechSynthesis) : la voix du recruteur ;
 *  - reconnaissance (SpeechRecognition, Chrome et Edge) : la réponse du candidat, avec fin détectée par un silence.
 */

// --- Synthèse vocale -------------------------------------------------------------
const langTag = (lang: string) => (lang === "en" ? "en-US" : "fr-FR");

export function speechSupported() {
  return "speechSynthesis" in window && getRecognitionCtor() !== null;
}

export function loadVoices(): Promise<SpeechSynthesisVoice[]> {
  const voices = window.speechSynthesis.getVoices();
  if (voices.length) return Promise.resolve(voices);
  return new Promise((resolve) => {
    const done = () => resolve(window.speechSynthesis.getVoices());
    window.speechSynthesis.addEventListener("voiceschanged", done, { once: true });
    setTimeout(done, 1500); // certains navigateurs n'émettent jamais l'événement
  });
}

/** Voix disponibles pour la langue, les plus naturelles d'abord (voix « Natural/Online » d'Edge, puis Google). */
export function voicesFor(voices: SpeechSynthesisVoice[], lang: string) {
  const prefix = lang === "en" ? "en" : "fr";
  const rank = (v: SpeechSynthesisVoice) =>
    (/natural|online|neural/i.test(v.name) ? 0 : /google/i.test(v.name) ? 1 : 2) + (v.lang === langTag(lang) ? 0 : 0.5);
  return voices.filter((v) => v.lang.toLowerCase().startsWith(prefix)).sort((a, b) => rank(a) - rank(b));
}

/** Découpe en phrases : Chrome coupe les énoncés trop longs. */
export function chunks(text: string) {
  // On ne coupe qu'après une ponctuation suivie d'un espace : « Node.js » ou « 2.5 » restent entiers.
  const parts = text.replace(/\s+/g, " ").trim().split(/(?<=[.!?…])\s+/);
  const out: string[] = [];
  for (const p of parts) {
    const last = out[out.length - 1];
    if (last && last.length + p.length < 180) out[out.length - 1] = `${last} ${p}`;
    else out.push(p);
  }
  return out.filter(Boolean);
}

export function stopSpeaking() {
  window.speechSynthesis.cancel();
}

export async function speakAsync(text: string, opts: { lang: string; voice?: SpeechSynthesisVoice | null; rate?: number; signal?: AbortSignal }) {
  for (const part of chunks(text)) {
    if (opts.signal?.aborted) return;
    await new Promise<void>((resolve) => {
      const u = new SpeechSynthesisUtterance(part);
      u.lang = langTag(opts.lang);
      if (opts.voice) u.voice = opts.voice;
      u.rate = opts.rate ?? 1;
      // filet de sécurité : certaines voix n'émettent jamais « end »
      const fallback = setTimeout(resolve, 2500 + part.length * 90);
      const finish = () => { clearTimeout(fallback); resolve(); };
      u.onend = finish;
      u.onerror = finish;
      opts.signal?.addEventListener("abort", () => { window.speechSynthesis.cancel(); finish(); }, { once: true });
      window.speechSynthesis.speak(u);
    });
  }
}

// --- Reconnaissance vocale ---------------------------------------------------------
interface RecognitionLike {
  lang: string; continuous: boolean; interimResults: boolean;
  onresult: ((e: { resultIndex: number; results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }> }) => void) | null;
  onend: (() => void) | null; onerror: ((e: { error: string }) => void) | null;
  start: () => void; stop: () => void; abort: () => void;
}

function getRecognitionCtor(): (new () => RecognitionLike) | null {
  const w = window as unknown as Record<string, unknown>;
  return (w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null) as (new () => RecognitionLike) | null;
}

export interface Listener {
  /** Texte final de la réponse ("" si rien n'a été dit). */
  result: Promise<string>;
  /** Le candidat a fini : on garde ce qui a été dit. */
  finish: () => void;
  /** Interruption (pause) : la promesse est rejetée avec AbortError. */
  abort: () => void;
}

export function listen(opts: {
  lang: string;
  silenceMs: number | null; // null : fin uniquement avec le bouton « J'ai terminé »
  noSpeechMs?: number; // délai avant d'abandonner si rien n'est dit
  maxMs?: number;
  onInterim?: (text: string) => void;
}): Listener {
  const Ctor = getRecognitionCtor();
  let finalText = "";
  let interim = "";
  let lastHeard = Date.now();
  const startedAt = Date.now();
  let state: "running" | "finishing" | "done" | "aborted" = "running";
  let rec: RecognitionLike | null = null;
  let resolveFn: (t: string) => void = () => {};
  let rejectFn: (e: Error) => void = () => {};
  const result = new Promise<string>((res, rej) => { resolveFn = res; rejectFn = rej; });

  const text = () => `${finalText} ${interim}`.replace(/\s+/g, " ").trim();
  const settle = () => {
    if (state === "done" || state === "aborted") return;
    state = "done";
    clearInterval(timer);
    resolveFn(text());
  };

  const startRec = () => {
    if (!Ctor) return rejectFn(new Error("La reconnaissance vocale n'est pas disponible : utilise Chrome ou Edge."));
    rec = new Ctor();
    rec.lang = langTag(opts.lang);
    rec.continuous = true;
    rec.interimResults = true;
    rec.onresult = (e) => {
      let temp = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const r = e.results[i];
        if (r.isFinal) finalText += ` ${r[0].transcript}`;
        else temp += r[0].transcript;
      }
      interim = temp;
      lastHeard = Date.now();
      opts.onInterim?.(text());
    };
    rec.onerror = (e) => {
      if (e.error === "not-allowed" || e.error === "service-not-allowed") {
        state = "aborted";
        clearInterval(timer);
        rejectFn(new Error("Accès au micro refusé : autorise-le dans la barre d'adresse du navigateur."));
      } else if (e.error === "network") {
        state = "aborted";
        clearInterval(timer);
        rejectFn(new Error("La reconnaissance vocale de Chrome a besoin d'internet."));
      }
      // "no-speech" et "aborted" : gérés par onend (redémarrage)
    };
    rec.onend = () => {
      if (state === "running") {
        try { startRec(); } catch { settle(); } // Chrome s'arrête seul après un silence : on relance
      } else if (state === "finishing") {
        settle();
      }
    };
    rec.start();
  };

  const stopRec = () => {
    if (state !== "running") return;
    state = "finishing";
    try { rec?.stop(); } catch { settle(); }
    setTimeout(settle, 1500); // si « end » n'arrive jamais
  };

  const timer = setInterval(() => {
    const now = Date.now();
    const said = text().length > 0;
    if (said && opts.silenceMs !== null && now - lastHeard > opts.silenceMs) stopRec();
    else if (!said && now - startedAt > (opts.noSpeechMs ?? 30_000)) stopRec();
    else if (now - startedAt > (opts.maxMs ?? 240_000)) stopRec();
  }, 200);

  startRec();
  return {
    result,
    finish: stopRec,
    abort: () => {
      if (state === "done" || state === "aborted") return;
      state = "aborted";
      clearInterval(timer);
      try { rec?.abort(); } catch { /* déjà arrêté */ }
      rejectFn(new DOMException("Interrompu", "AbortError"));
    },
  };
}

// --- Niveau du micro (animation) -----------------------------------------------------
export async function micLevel(onLevel: (v: number) => void): Promise<() => void> {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const ctx = new AudioContext();
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 512;
    ctx.createMediaStreamSource(stream).connect(analyser);
    const data = new Uint8Array(analyser.fftSize);
    let raf = 0;
    let last = 0;
    const loop = (t: number) => {
      raf = requestAnimationFrame(loop);
      if (t - last < 60) return;
      last = t;
      analyser.getByteTimeDomainData(data);
      let sum = 0;
      for (const v of data) sum += ((v - 128) / 128) ** 2;
      onLevel(Math.min(1, Math.sqrt(sum / data.length) * 4));
    };
    raf = requestAnimationFrame(loop);
    return () => {
      cancelAnimationFrame(raf);
      stream.getTracks().forEach((tr) => tr.stop());
      ctx.close();
    };
  } catch {
    return () => {};
  }
}
