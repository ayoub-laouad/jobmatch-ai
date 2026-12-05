import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Keyboard, Mic, Square, Volume2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";

import { api } from "@/api/client";
import type { InterviewQuestion, InterviewSession } from "@/api/types";
import { VoiceInterview } from "@/components/app/VoiceInterview";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { keys, useInterview } from "@/hooks/queries";
import { speak, useDictation } from "@/hooks/useSpeech";
import { QUESTION_TYPE_LABEL } from "@/lib/labels";
import { speakAsync, speechSupported, stopSpeaking } from "@/lib/voice";
import { cn } from "@/lib/utils";

const tone = (score10: number) => (score10 >= 7 ? "text-strong" : score10 >= 4 ? "text-medium" : "text-weak");
const tone100 = (s: number) => (s > 70 ? "text-strong" : s >= 40 ? "text-medium" : "text-weak");

function List({ title, items }: { title: string; items?: string[] }) {
  if (!items?.length) return null;
  return (
    <div>
      <p className="text-sm font-medium">{title}</p>
      <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm">{items.map((x) => <li key={x}>{x}</li>)}</ul>
    </div>
  );
}

function Feedback({ q }: { q: InterviewQuestion }) {
  const [showBetter, setShowBetter] = useState(false);
  if (q.score === null) return null;
  return (
    <div className="mt-6 space-y-4 rounded-lg border bg-card p-5" aria-live="polite">
      <div className="flex items-baseline gap-3">
        <span className={cn("tabular text-4xl font-semibold", tone(q.score))}>{q.score}</span>
        <span className="text-muted-foreground">/ 10</span>
      </div>
      {q.feedback && <p className="leading-relaxed">{q.feedback}</p>}
      <div className="grid gap-4 sm:grid-cols-2">
        <List title="Ce qui marche" items={q.strengths} />
        <List title="À améliorer" items={q.improvements} />
      </div>
      {q.improved_answer && (
        <div>
          <Button variant="link" className="px-0" onClick={() => setShowBetter(!showBetter)}>
            {showBetter ? "Masquer la réponse améliorée" : "Voir une réponse améliorée"}
          </Button>
          {showBetter && <p className="whitespace-pre-line rounded-md bg-muted p-4 text-sm leading-relaxed">{q.improved_answer}</p>}
        </div>
      )}
    </div>
  );
}

const MODE_KEY = "jobmatch.interviewMode";
export const preferredMode = (): "voice" | "text" =>
  (localStorage.getItem(MODE_KEY) as "voice" | "text" | null) ?? (speechSupported() ? "voice" : "text");

function Summary({ s }: { s: InterviewSession }) {
  const score = Math.round(s.overall_score ?? 0);
  const [reading, setReading] = useState(false);
  useEffect(() => stopSpeaking, []);
  const readAloud = async () => {
    if (reading) { stopSpeaking(); setReading(false); return; }
    setReading(true);
    const fr = s.language !== "en";
    const parts = [s.summary.verdict,
      s.summary.strengths?.length ? `${fr ? "Tes points forts" : "Your strengths"} : ${s.summary.strengths.join(". ")}.` : "",
      s.summary.improvements?.length ? `${fr ? "À travailler" : "To work on"} : ${s.summary.improvements.join(". ")}.` : ""];
    await speakAsync(parts.filter(Boolean).join(" "), { lang: s.language });
    setReading(false);
  };
  return (
    <div className="space-y-8">
      <div>
        <div className="flex items-center justify-between gap-3">
          <p className="text-sm text-muted-foreground">Bilan de l'entretien</p>
          {"speechSynthesis" in window && s.summary.verdict && (
            <Button variant="ghost" size="sm" onClick={readAloud}><Volume2 />{reading ? "Arrêter" : "Écouter le bilan"}</Button>
          )}
        </div>
        <p className={cn("tabular text-6xl font-semibold", tone100(score))}>{score}<span className="text-2xl font-normal text-muted-foreground">/100</span></p>
        {s.summary.verdict && <p className="mt-3 max-w-prose text-lg leading-relaxed">{s.summary.verdict}</p>}
      </div>
      <div className="grid gap-6 sm:grid-cols-3">
        <List title="Points forts" items={s.summary.strengths} />
        <List title="Axes de progrès" items={s.summary.improvements} />
        <List title="Pour préparer le vrai entretien" items={s.summary.next_steps} />
      </div>
      <section>
        <h2 className="text-lg font-semibold">Tes réponses</h2>
        <ol className="mt-3 space-y-5">
          {s.questions.map((q, i) => (
            <li key={q.id} className="grid grid-cols-[2.5rem_1fr] gap-3">
              <span className={cn("tabular text-lg font-semibold", q.score !== null ? tone(q.score) : "text-muted-foreground")}>
                {q.score ?? "–"}
              </span>
              <div>
                <p className="font-medium">{i + 1}. {q.question}</p>
                <p className="mt-1 whitespace-pre-line text-sm text-muted-foreground">{q.answer || "Pas de réponse."}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}

export default function InterviewPage() {
  const id = Number(useParams().id);
  const { data: s, isLoading, error } = useInterview(id);
  const qc = useQueryClient();
  const [index, setIndex] = useState<number | null>(null);
  const [draft, setDraft] = useState("");
  const [mode, setModeState] = useState(preferredMode);
  const setMode = (m: "voice" | "text") => { localStorage.setItem(MODE_KEY, m); setModeState(m); };

  const current = s ? (index ?? Math.max(0, s.questions.findIndex((q) => q.score === null))) : 0;
  const q = s?.questions[current];
  useEffect(() => setDraft(q?.answer ?? ""), [q?.id, q?.answer]);

  const onText = useCallback((t: string) => setDraft((d) => (d ? `${d} ${t}` : t)), []);
  const dictation = useDictation(s?.language ?? "fr", onText);

  const save = (next: InterviewSession) => {
    qc.setQueryData(keys.interview(id), next);
    qc.invalidateQueries({ queryKey: keys.interviews });
    if (next.warning) toast.warning(next.warning);
  };
  const answer = useMutation({
    mutationFn: () => api<InterviewSession>(`/interviews/${id}/questions/${q!.id}/answer`, { method: "POST", json: { answer: draft } }),
    onSuccess: save,
    onError: (e) => toast.error(e.message),
  });
  const finish = useMutation({
    mutationFn: () => api<InterviewSession>(`/interviews/${id}/finish`, { method: "POST" }),
    onSuccess: save,
    onError: (e) => toast.error(e.message),
  });

  if (isLoading) return <Skeleton className="mx-auto h-96 max-w-3xl" />;
  if (error || !s || !q) return <p className="py-20 text-center">{error?.message ?? "Simulation introuvable"}</p>;

  const answered = s.questions.filter((x) => x.score !== null).length;
  const last = current === s.questions.length - 1;

  return (
    <div className="mx-auto max-w-3xl">
      <Link to="/entretiens" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" /> Entretiens
      </Link>
      <h1 className="mt-6 text-2xl font-semibold">{s.role}{s.company && <span className="text-muted-foreground">, {s.company}</span>}</h1>

      {s.status === "in_progress" && (
        <div className="mt-5 inline-flex rounded-md border bg-card p-1" role="radiogroup" aria-label="Mode de réponse">
          {([["voice", "À l'oral", Mic], ["text", "À l'écrit", Keyboard]] as const).map(([m, label, Icon]) => (
            <button key={m} role="radio" aria-checked={mode === m} onClick={() => setMode(m)}
                    disabled={m === "voice" && !speechSupported()}
                    className={cn("inline-flex items-center gap-2 rounded px-3 py-1.5 text-sm transition-colors disabled:opacity-40",
                                  mode === m ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground")}>
              <Icon className="size-4" />{label}
            </button>
          ))}
        </div>
      )}

      {s.status === "completed" ? (
        <div className="mt-8"><Summary s={s} /></div>
      ) : mode === "voice" && speechSupported() ? (
        <VoiceInterview session={s} onUpdate={save} />
      ) : (
        <>
          <nav className="mt-6 flex flex-wrap gap-1.5" aria-label="Questions">
            {s.questions.map((x, i) => (
              <button key={x.id} onClick={() => setIndex(i)} aria-current={i === current ? "step" : undefined}
                      aria-label={`Question ${i + 1}${x.score !== null ? `, notée ${x.score} sur 10` : ""}`}
                      className={cn("tabular size-9 rounded-md border text-sm transition-colors",
                                    i === current ? "border-primary bg-primary text-primary-foreground"
                                      : x.score !== null ? cn("bg-card font-semibold", tone(x.score)) : "bg-card text-muted-foreground")}>
                {i + 1}
              </button>
            ))}
          </nav>

          <section className="mt-8">
            <p className="text-sm text-muted-foreground">
              Question {current + 1} sur {s.questions.length}, {QUESTION_TYPE_LABEL[q.type]?.toLowerCase()}
            </p>
            <div className="mt-2 flex items-start gap-3">
              <h2 className="flex-1 text-xl font-medium leading-snug">{q.question}</h2>
              <Button variant="ghost" size="icon" onClick={() => speak(q.question, s.language)} aria-label="Écouter la question">
                <Volume2 />
              </Button>
            </div>

            <div className="relative mt-5">
              <Textarea rows={8} value={draft + (dictation.interim ? ` ${dictation.interim}` : "")}
                        onChange={(e) => setDraft(e.target.value)} disabled={answer.isPending}
                        placeholder="Réponds comme en vrai entretien. Pour une question sur ton expérience : situation, ce que tu as fait, résultat."
                        aria-label="Ta réponse" className="text-[15px] leading-relaxed" />
            </div>
            {dictation.error && <p className="mt-2 text-sm text-destructive">{dictation.error}</p>}
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <Button onClick={() => { dictation.stop(); answer.mutate(); }} disabled={answer.isPending || draft.trim().length < 2}>
                {answer.isPending ? "Évaluation…" : q.score !== null ? "Réévaluer ma réponse" : "Valider ma réponse"}
              </Button>
              {dictation.supported && (
                <Button variant="outline" onClick={dictation.listening ? dictation.stop : dictation.start}>
                  {dictation.listening ? <><Square className="fill-current" />Arrêter la dictée</> : <><Mic />Répondre à l'oral</>}
                </Button>
              )}
              {dictation.listening && <span className="flex items-center gap-2 text-sm text-weak"><span className="size-2 animate-pulse rounded-full bg-weak" />Écoute…</span>}
              <div className="ml-auto flex gap-2">
                {!last && q.score !== null && <Button variant="outline" onClick={() => setIndex(current + 1)}>Question suivante</Button>}
                {answered > 0 && (last || answered === s.questions.length) && (
                  <Button variant={answered === s.questions.length ? "default" : "outline"} onClick={() => finish.mutate()} disabled={finish.isPending}>
                    {finish.isPending ? "Bilan en cours…" : "Terminer et voir le bilan"}
                  </Button>
                )}
              </div>
            </div>
            <Feedback q={q} />
          </section>
        </>
      )}
    </div>
  );
}
