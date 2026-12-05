import { Mic, Pause, Play, RotateCcw, Volume2 } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "@/api/client";
import type { InterviewSession } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { useProfile } from "@/hooks/queries";
import { type Listener, listen, loadVoices, micLevel, speakAsync, stopSpeaking, voicesFor } from "@/lib/voice";
import { cn } from "@/lib/utils";

type Phase = "setup" | "speaking" | "listening" | "thinking" | "paused";
interface Line { who: "interviewer" | "candidate"; text: string }

const SETTINGS_KEY = "jobmatch.voiceSettings";
const PERSONA: Record<string, { fr: string; en: string }> = {
  hr: { fr: "Recruteur RH", en: "HR recruiter" },
  tech: { fr: "Responsable technique", en: "Technical lead" },
  mixed: { fr: "Jury RH et technique", en: "HR and technical panel" },
};

function loadSettings() {
  try {
    return { voiceURI: "", silence: 3000 as number | null, rate: 1, ...JSON.parse(localStorage.getItem(SETTINGS_KEY) ?? "{}") };
  } catch {
    return { voiceURI: "", silence: 3000 as number | null, rate: 1 };
  }
}

function scripts(s: InterviewSession, firstName: string) {
  const n = s.questions.length;
  if (s.language === "en") {
    const who = { hr: "I'm in charge of recruitment and I'll ask you about your background and motivation",
                  tech: "I'm part of the technical team and I'll ask you about your skills",
                  mixed: "I'll ask you about your background and your technical skills" }[s.interviewer] ?? "";
    return {
      intro: `Hello${firstName ? " " + firstName : ""}, thank you for joining us. ${who}, for the ${s.role} position${s.company ? " at " + s.company : ""}. We have ${n} questions. If a question is unclear, just ask me to rephrase it. Let's begin.`,
      noAnswer: "Sorry, I didn't hear anything. Let me repeat the question.",
      transitions: ["Let's move on.", "Next question.", "Let's change topic."],
      askQuestions: "Before we finish, do you have any questions for us?",
      anyOther: "Anything else you'd like to ask?",
      closing: "Thank you very much, the interview is over. I'm preparing your feedback.",
    };
  }
  const who = { hr: "Je m'occupe du recrutement et je vais vous poser quelques questions sur votre parcours et vos motivations",
                tech: "Je fais partie de l'équipe technique et je vais vous interroger sur vos compétences",
                mixed: "Je vais vous poser des questions sur votre parcours et sur vos compétences techniques" }[s.interviewer] ?? "";
  return {
    intro: `Bonjour${firstName ? " " + firstName : ""}, merci d'être avec nous. ${who}, pour le poste de ${s.role}${s.company ? " chez " + s.company : ""}. L'entretien comporte ${n} questions. Si une question n'est pas claire, n'hésitez pas à me demander de la reformuler. Commençons.`,
    noAnswer: "Excusez-moi, je ne vous ai pas entendu. Je répète la question.",
    transitions: ["Passons à la question suivante.", "Changeons de sujet.", "Autre question."],
    askQuestions: "Avant de terminer, avez-vous des questions pour nous ?",
    anyOther: "Avez-vous une autre question ?",
    closing: "Merci beaucoup, l'entretien est terminé. Je prépare votre bilan.",
  };
}

/** Le cercle du recruteur : pulse quand il parle, suit ta voix quand tu réponds, tourne quand il réfléchit. */
function Orb({ phase, level }: { phase: Phase; level: number }) {
  const scale = phase === "listening" ? 1 + level * 0.35 : 1;
  return (
    <div className="relative grid size-44 place-items-center" aria-hidden>
      <div className={cn("absolute inset-0 rounded-full transition-transform duration-100",
                         phase === "listening" ? "bg-saffron/25" : "bg-primary/10",
                         phase === "speaking" && "motion-safe:animate-[pulse_1.6s_ease-in-out_infinite]")}
           style={{ transform: `scale(${scale})` }} />
      <div className={cn("absolute inset-4 rounded-full border-2 border-dashed",
                         phase === "thinking" ? "border-primary/60 motion-safe:animate-[spin_6s_linear_infinite]" : "border-transparent")} />
      <div className={cn("grid size-24 place-items-center rounded-full text-primary-foreground shadow-lg transition-colors",
                         phase === "listening" ? "bg-saffron text-foreground" : "bg-primary")}>
        {phase === "listening" ? <Mic className="size-9" /> : <Volume2 className="size-9" />}
      </div>
    </div>
  );
}

export function VoiceInterview({ session, onUpdate }: { session: InterviewSession; onUpdate: (s: InterviewSession) => void }) {
  const { data: me } = useProfile();
  const [settings, setSettings] = useState(loadSettings);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [phase, setPhase] = useState<Phase>("setup");
  const [lines, setLines] = useState<Line[]>([]);
  const [live, setLive] = useState("");
  const [level, setLevel] = useState(0);
  const [error, setError] = useState("");
  const sessionRef = useRef(session);
  const ctrlRef = useRef<AbortController | null>(null);
  const listenerRef = useRef<Listener | null>(null);
  const repeatRef = useRef(false);
  const introDone = useRef(session.questions.some((q) => q.score !== null));
  const lastAsked = useRef<string | null>(null); // dernière question posée (pas de transition ni de doublon si on la répète)
  const closingDone = useRef(false);
  sessionRef.current = session;

  useEffect(() => { loadVoices().then((v) => setVoices(voicesFor(v, session.language))); }, [session.language]);
  useEffect(() => { localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings)); }, [settings]);
  const voice = voices.find((v) => v.voiceURI === settings.voiceURI) ?? voices[0] ?? null;

  // Niveau du micro pendant l'écoute
  useEffect(() => {
    if (phase !== "listening") { setLevel(0); return; }
    let stop: (() => void) | null = null;
    let cancelled = false;
    micLevel(setLevel).then((s) => (cancelled ? s() : (stop = s)));
    return () => { cancelled = true; stop?.(); };
  }, [phase]);

  const stopAll = useCallback(() => {
    ctrlRef.current?.abort();
    listenerRef.current?.abort();
    stopSpeaking();
  }, []);
  useEffect(() => stopAll, [stopAll]); // quitter la page coupe la voix et le micro

  const run = useCallback(async () => {
    const ctrl = new AbortController();
    ctrlRef.current = ctrl;
    setError("");
    const text = scripts(sessionRef.current, me?.profile.first_name ?? "");
    const abortError = () => new DOMException("Interrompu", "AbortError");
    const say = async (t: string) => {
      setPhase("speaking");
      setLines((l) => (l.length && l[l.length - 1].who === "interviewer" && l[l.length - 1].text === t
        ? l : [...l, { who: "interviewer", text: t }]));
      await speakAsync(t, { lang: sessionRef.current.language, voice, rate: settings.rate, signal: ctrl.signal });
      if (ctrl.signal.aborted) throw abortError();
    };
    const hear = async (patient = false) => {
      setPhase("listening");
      setLive("");
      const l = listen({ lang: sessionRef.current.language, silenceMs: settings.silence, onInterim: setLive,
                         noSpeechMs: patient ? 90_000 : 30_000 });
      listenerRef.current = l;
      const t = await l.result;
      setLive("");
      return t;
    };
    const candidateSaid = (t: string) => setLines((l) => [...l, { who: "candidate", text: t }]);

    try {
      if (!introDone.current) {
        await say(text.intro);
        introDone.current = true;
      }
      for (;;) {
        const s = sessionRef.current;
        const idx = s.questions.findIndex((q) => q.score === null);
        if (idx === -1) break;
        const q = s.questions[idx];
        const isNew = lastAsked.current !== q.id;
        const transition = isNew && lastAsked.current && !q.follow_up
          ? text.transitions[idx % text.transitions.length] + " " : "";
        lastAsked.current = q.id;
        await say(transition + q.question);

        // Échange sur cette question : le candidat peut demander une reformulation, du temps, poser une question...
        let silent = 0;
        let patient = false;
        for (;;) {
          const utterance = await hear(patient);
          if (!utterance) {
            if (silent++ === 0) { await say(`${text.noAnswer} ${q.question}`); continue; }
            setPhase("paused");
            setError("Aucune réponse entendue. Vérifie ton micro, puis clique sur « Reprendre ».");
            return;
          }
          candidateSaid(utterance);
          setPhase("thinking");
          const res = await api<{ intent: string; say: string; final: boolean; session: InterviewSession }>(
            `/interviews/${s.id}/questions/${q.id}/turn`, { method: "POST", json: { utterance } });
          sessionRef.current = res.session;
          onUpdate(res.session);
          if (ctrl.signal.aborted) throw abortError();
          if (res.say) await say(res.say);
          if (res.final) break;
          patient = res.intent === "wait";
        }
      }

      // Comme en vrai : « Avez-vous des questions ? »
      if (!closingDone.current) {
        await say(text.askQuestions);
        for (let i = 0; i < 3; i++) {
          const utterance = await hear();
          if (!utterance) break;
          candidateSaid(utterance);
          setPhase("thinking");
          const r = await api<{ done: boolean; say: string }>(`/interviews/${sessionRef.current.id}/closing`,
                                                               { method: "POST", json: { utterance } });
          if (r.say) await say(r.say);
          if (r.done || i === 2) break;
          await say(text.anyOther);
        }
        closingDone.current = true;
      }
      await say(text.closing);
      setPhase("thinking");
      onUpdate(await api<InterviewSession>(`/interviews/${sessionRef.current.id}/finish`, { method: "POST" }));
    } catch (e) {
      if ((e as Error).name === "AbortError") {
        if (repeatRef.current) {
          repeatRef.current = false;
          setTimeout(() => run(), 0); // « Répéter la question » : on repose la question en cours
          return;
        }
        setPhase("paused");
        return;
      }
      setPhase("paused");
      setError((e as Error).message);
    }
  }, [me?.profile.first_name, onUpdate, settings.rate, settings.silence, voice]);

  const pause = () => { stopAll(); setPhase("paused"); };
  const repeat = () => { repeatRef.current = true; stopAll(); };

  const persona = PERSONA[session.interviewer]?.[session.language] ?? PERSONA.mixed.fr;
  const current = session.questions.findIndex((q) => q.score === null);
  const total = session.questions.length;
  const lastInterviewer = [...lines].reverse().find((l) => l.who === "interviewer")?.text;
  const status = { setup: "", speaking: "Le recruteur parle", listening: "À vous : répondez à voix haute",
                   thinking: "Le recruteur réfléchit…", paused: "En pause" }[phase];

  if (phase === "setup") {
    return (
      <div className="mt-8 rounded-lg border bg-card p-6">
        <h2 className="text-lg font-semibold">
          Entretien à l'oral : {{ hr: "un recruteur RH", tech: "un responsable technique", mixed: "un jury RH et technique" }[session.interviewer] ?? "un recruteur"}
        </h2>
        <p className="mt-1 max-w-prose text-sm text-muted-foreground">
          Le recruteur pose les questions à voix haute et tu réponds au micro, sans rien taper. Parle-lui comme à une
          vraie personne : demande-lui de reformuler, de répéter, un moment pour réfléchir, ou pose-lui une question.
          Ta parole est envoyée quand tu marques une pause, ou avec « J'ai terminé ». Les notes s'affichent à la fin.
          Utilise Chrome ou Edge, avec un casque si possible.
        </p>
        <div className="mt-5 grid gap-4 sm:grid-cols-3">
          <div className="space-y-1.5">
            <Label htmlFor="voice">Voix du recruteur</Label>
            <select id="voice" value={voice?.voiceURI ?? ""} onChange={(e) => setSettings({ ...settings, voiceURI: e.target.value })}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
              {voices.length === 0 && <option value="">Voix par défaut</option>}
              {voices.map((v) => <option key={v.voiceURI} value={v.voiceURI}>{v.name.replace(/^(Microsoft|Google)\s*/, "")}</option>)}
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="silence">Fin de ta réponse</Label>
            <select id="silence" value={settings.silence ?? "manual"}
                    onChange={(e) => setSettings({ ...settings, silence: e.target.value === "manual" ? null : Number(e.target.value) })}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
              <option value={2000}>Après 2 s de silence</option>
              <option value={3000}>Après 3 s de silence</option>
              <option value={5000}>Après 5 s de silence</option>
              <option value="manual">Seulement avec le bouton</option>
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="rate">Débit de parole</Label>
            <select id="rate" value={settings.rate} onChange={(e) => setSettings({ ...settings, rate: Number(e.target.value) })}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
              <option value={0.9}>Posé</option>
              <option value={1}>Normal</option>
              <option value={1.1}>Rapide</option>
            </select>
          </div>
        </div>
        <div className="mt-6 flex flex-wrap gap-2">
          <Button onClick={() => run()}><Play />{introDone.current ? "Reprendre l'entretien" : "Commencer l'entretien"}</Button>
          <Button variant="outline" onClick={() => speakAsync(session.language === "en" ? "Hello, can you hear me clearly?" : "Bonjour, vous m'entendez bien ?",
                                                                { lang: session.language, voice, rate: settings.rate })}>
            <Volume2 />Tester la voix
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="mt-6">
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-muted-foreground">
        <span>{persona}</span>
        <span className="tabular">
          {current === -1 ? "Toutes les questions sont posées" : `Question ${current + 1} sur ${total}`}
          {current >= 0 && session.questions[current]?.follow_up && " (relance)"}
        </span>
      </div>

      <div className="mt-6 flex flex-col items-center text-center">
        <Orb phase={phase} level={level} />
        <p className="mt-6 text-sm font-medium text-muted-foreground" aria-live="polite">{status}</p>
        {lastInterviewer && (
          <p className="mt-3 max-w-2xl text-balance text-xl font-medium leading-snug">{lastInterviewer}</p>
        )}
        <p className={cn("mt-5 min-h-12 max-w-2xl text-balance leading-relaxed", live ? "text-foreground" : "text-muted-foreground")}>
          {phase === "listening" ? live || "…" : ""}
        </p>
        {error && <p role="alert" className="mt-2 max-w-xl text-sm text-destructive">{error}</p>}

        <div className="mt-6 flex flex-wrap justify-center gap-2">
          {phase === "listening" && <Button onClick={() => listenerRef.current?.finish()}>J'ai terminé</Button>}
          {(phase === "listening" || phase === "speaking") && (
            <Button variant="outline" onClick={repeat}><RotateCcw />Répéter la question</Button>
          )}
          {phase === "paused" ? (
            <Button onClick={() => run()}><Play />Reprendre</Button>
          ) : (
            <Button variant="ghost" onClick={pause} disabled={phase === "thinking"}><Pause />Pause</Button>
          )}
        </div>
      </div>

      {lines.length > 0 && (
        <details className="mx-auto mt-10 max-w-2xl">
          <summary className="cursor-pointer text-sm text-muted-foreground">Transcription de l'entretien</summary>
          <ol className="mt-3 space-y-3">
            {lines.map((l, i) => (
              <li key={i} className={cn("rounded-lg px-4 py-2.5 text-sm leading-relaxed",
                                        l.who === "interviewer" ? "mr-10 bg-card" : "ml-10 bg-accent")}>
                <span className="mb-0.5 block text-xs text-muted-foreground">{l.who === "interviewer" ? persona : "Toi"}</span>
                {l.text}
              </li>
            ))}
          </ol>
        </details>
      )}
    </div>
  );
}
