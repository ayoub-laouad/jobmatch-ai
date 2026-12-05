import { useCallback, useEffect, useRef, useState } from "react";

/* Reconnaissance vocale du navigateur (Chrome, Edge) : gratuite, aucune clé nécessaire. */
interface SpeechRecognitionLike {
  lang: string; continuous: boolean; interimResults: boolean;
  onresult: ((e: { resultIndex: number; results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }> }) => void) | null;
  onend: (() => void) | null; onerror: ((e: { error: string }) => void) | null;
  start: () => void; stop: () => void;
}

function getRecognition(): (new () => SpeechRecognitionLike) | null {
  const w = window as unknown as Record<string, unknown>;
  return (w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null) as (new () => SpeechRecognitionLike) | null;
}

export function useDictation(lang: string, onText: (finalText: string) => void) {
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [error, setError] = useState("");
  const rec = useRef<SpeechRecognitionLike | null>(null);
  const supported = getRecognition() !== null;

  const stop = useCallback(() => rec.current?.stop(), []);
  const start = useCallback(() => {
    const Ctor = getRecognition();
    if (!Ctor) return;
    const r = new Ctor();
    r.lang = lang === "en" ? "en-US" : "fr-FR";
    r.continuous = true;
    r.interimResults = true;
    r.onresult = (e) => {
      let temp = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const res = e.results[i];
        if (res.isFinal) onText(res[0].transcript.trim());
        else temp += res[0].transcript;
      }
      setInterim(temp);
    };
    r.onerror = (e) => setError(e.error === "not-allowed" ? "Micro refusé : autorise-le dans le navigateur." : `Micro : ${e.error}`);
    r.onend = () => { setListening(false); setInterim(""); };
    setError("");
    rec.current = r;
    r.start();
    setListening(true);
  }, [lang, onText]);

  useEffect(() => () => rec.current?.stop(), []);
  return { supported, listening, interim, error, start, stop };
}

export function speak(text: string, lang: string) {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = lang === "en" ? "en-US" : "fr-FR";
  u.rate = 1;
  window.speechSynthesis.speak(u);
}
