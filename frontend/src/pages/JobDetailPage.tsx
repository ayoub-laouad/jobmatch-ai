import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Check, ExternalLink, FileText, MessageSquareText, Sparkles, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import { api } from "@/api/client";
import type { Application, InterviewSession, JobDetail, MatchDetail, MissingSkill } from "@/api/types";
import { ScoreNumber, ScoreRuler } from "@/components/app/Score";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { keys, useHealth, useJob } from "@/hooks/queries";
import { REMOTE_LABEL, SOURCE_LABEL, relativeDate } from "@/lib/labels";
import { cn } from "@/lib/utils";

const IMPORTANCE: Record<MissingSkill["importance"], { label: string; hint: string }> = {
  critique: { label: "Critiques", hint: "Exigées en priorité par l'offre" },
  important: { label: "Importantes", hint: "Exigées, mais moins centrales" },
  souhaitable: { label: "Souhaitables", hint: "Un plus, pas un prérequis" },
};

function SkillList({ title, skills, owned }: { title: string; skills: string[]; owned: Set<string> }) {
  if (!skills.length) return null;
  return (
    <section>
      <h2 className="text-sm font-medium text-muted-foreground">{title}</h2>
      <ul className="mt-2 flex flex-wrap gap-1.5">
        {skills.map((s) => (
          <li key={s}
              className={cn("inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-sm",
                            owned.has(s) ? "border-strong/30 bg-strong/5" : "bg-card")}>
            {owned.has(s) && <Check className="size-3.5 text-strong" aria-label="Dans ton profil" />}
            {s}
          </li>
        ))}
      </ul>
    </section>
  );
}

function MatchPanel({ m }: { m: MatchDetail }) {
  const groups = (["critique", "important", "souhaitable"] as const)
    .map((k) => ({ k, items: m.missing_skills.filter((s) => s.importance === k) }))
    .filter((g) => g.items.length);
  return (
    <div className="space-y-8">
      <div>
        <ScoreNumber score={m.score} band={m.band} size="xl" />
        <p className="mt-3 text-sm text-muted-foreground">
          Chaque segment est un critère : sa largeur est son poids, la partie colorée ce que ton profil couvre.
        </p>
        <div className="mt-5"><ScoreRuler criteria={m.criteria} band={m.band} /></div>
      </div>

      {groups.length > 0 && (
        <section>
          <h2 className="font-semibold">Compétences à acquérir</h2>
          <div className="mt-3 space-y-5">
            {groups.map(({ k, items }) => (
              <div key={k}>
                <p className="text-sm"><span className="font-medium">{IMPORTANCE[k].label}</span>
                  <span className="text-muted-foreground"> : {IMPORTANCE[k].hint.toLowerCase()}</span></p>
                <ul className="mt-2 space-y-2">
                  {items.map((s) => (
                    <li key={s.name} className="flex flex-wrap items-baseline justify-between gap-x-3 text-sm">
                      <span className="font-medium">{s.name}</span>
                      <span className="flex gap-3">
                        {s.resources.map((r) => (
                          <a key={r.label} href={r.url} target="_blank" rel="noreferrer"
                             className="text-xs text-primary underline-offset-4 hover:underline">{r.label}</a>
                        ))}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </section>
      )}

      {m.matched_skills.some((s) => s.how === "déduite") && (
        <p className="text-xs text-muted-foreground">
          Certaines compétences sont déduites de ton profil (ex. Django implique Python) et comptent partiellement.
          Ajoute-les à ton profil si tu les maîtrises.
        </p>
      )}
    </div>
  );
}

export default function JobDetailPage() {
  const id = Number(useParams().id);
  const { data: job, isLoading, error } = useJob(id);
  const { data: health } = useHealth();
  const [showFull, setShowFull] = useState(false);
  const qc = useQueryClient();
  const navigate = useNavigate();

  const analyze = useMutation({
    mutationFn: () => api<JobDetail>(`/jobs/${id}/analyze`, { method: "POST" }),
    onSuccess: (j) => {
      qc.setQueryData(keys.job(id), j);
      qc.invalidateQueries({ queryKey: ["jobs"] });
      toast.success("Offre analysée par l'IA, score mis à jour");
    },
    onError: (e) => toast.error(e.message),
  });
  const prepare = useMutation({
    mutationFn: () => api<Application>("/applications", { method: "POST", json: { job_id: id } }),
    onSuccess: (a) => {
      qc.setQueryData(keys.application(a.id), a);
      qc.invalidateQueries({ queryKey: keys.applications });
      if (a.warning) toast.warning(a.warning);
      navigate(`/candidatures/${a.id}`);
    },
    onError: (e) => toast.error(e.message),
  });
  const practice = useMutation({
    mutationFn: (interviewer: "hr" | "tech" | "mixed") =>
      api<InterviewSession>("/interviews", { method: "POST", json: { job_id: id, interviewer } }),
    onSuccess: (s) => {
      qc.setQueryData(keys.interview(s.id), s);
      qc.invalidateQueries({ queryKey: keys.interviews });
      if (s.warning) toast.warning(s.warning);
      navigate(`/entretiens/${s.id}`);
    },
    onError: (e) => toast.error(e.message),
  });
  const remove = useMutation({
    mutationFn: () => api(`/jobs/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      toast.success("Offre supprimée");
      navigate("/");
    },
  });

  if (isLoading) return <div className="space-y-4"><Skeleton className="h-10 w-2/3" /><Skeleton className="h-64 w-full" /></div>;
  if (error || !job) return (
    <div className="py-20 text-center">
      <p className="font-medium">{error?.message ?? "Offre introuvable"}</p>
      <Button asChild variant="link"><Link to="/">Revenir aux offres</Link></Button>
    </div>
  );

  const owned = new Set((job.match_detail?.matched_skills ?? []).map((s) => s.name));
  const meta = [job.company, job.location, REMOTE_LABEL[job.remote], job.contract_type, job.salary].filter(Boolean);
  const facts = [
    job.experience_min_years ? `${job.experience_min_years} an(s) d'expérience minimum` : "",
    job.education_level ? `Niveau ${job.education_level}` : "",
  ].filter(Boolean);
  const longDescription = job.description.length > 1200;

  return (
    <div>
      <Link to="/" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" /> Toutes les offres
      </Link>

      <div className="mt-6 grid gap-10 lg:grid-cols-[minmax(0,1fr)_22rem] lg:gap-12">
        <article className="min-w-0 space-y-8">
          <header>
            <h1 className="text-3xl font-semibold leading-tight">{job.title}</h1>
            <p className="mt-2 text-muted-foreground">{meta.join(", ")}</p>
            <p className="mt-1 text-xs text-muted-foreground">
              {SOURCE_LABEL[job.source] ?? job.source}, publiée {relativeDate(job.published_at ?? job.created_at)}
              {job.analyzed_by === "llm" ? ", analysée par l'IA" : ", analyse automatique simple"}
            </p>
            <div className="mt-5 flex flex-wrap gap-2">
              <Button onClick={() => prepare.mutate()} disabled={prepare.isPending}>
                <FileText />{prepare.isPending ? "Préparation du dossier… (jusqu'à 30 s)" : "Préparer ma candidature"}
              </Button>
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="outline" disabled={practice.isPending}>
                    <MessageSquareText />{practice.isPending ? "Préparation des questions…" : "M'entraîner à l'entretien"}
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="start">
                  <DropdownMenuItem onSelect={() => practice.mutate("hr")}>Entretien RH</DropdownMenuItem>
                  <DropdownMenuItem onSelect={() => practice.mutate("tech")}>Entretien technique</DropdownMenuItem>
                  <DropdownMenuItem onSelect={() => practice.mutate("mixed")}>RH et technique</DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
              {job.url && (
                <Button asChild variant="outline">
                  <a href={job.url} target="_blank" rel="noreferrer"><ExternalLink />Voir l'offre</a>
                </Button>
              )}
              {job.analyzed_by === "rules" && health?.llm.configured && (
                <Button variant="outline" onClick={() => analyze.mutate()} disabled={analyze.isPending}>
                  <Sparkles />{analyze.isPending ? "Analyse en cours…" : "Affiner l'analyse avec l'IA"}
                </Button>
              )}
              {job.is_imported && (
                <Button variant="ghost" onClick={() => remove.mutate()} disabled={remove.isPending}>
                  <Trash2 />Supprimer
                </Button>
              )}
            </div>
          </header>

          {job.summary && <p className="max-w-prose text-[17px] leading-relaxed">{job.summary}</p>}

          {job.missions.length > 0 && (
            <section>
              <h2 className="text-sm font-medium text-muted-foreground">Missions</h2>
              <ul className="mt-2 max-w-prose list-disc space-y-1 pl-5">
                {job.missions.map((m) => <li key={m}>{m}</li>)}
              </ul>
            </section>
          )}

          <SkillList title="Compétences exigées" skills={job.required_skills} owned={owned} />
          <SkillList title="Compétences souhaitées" skills={job.nice_to_have_skills} owned={owned} />
          <SkillList title="Savoir-être" skills={job.soft_skills} owned={owned} />
          {facts.length > 0 && <p className="text-sm">{facts.join(". ")}.</p>}

          <section>
            <h2 className="text-sm font-medium text-muted-foreground">Description complète</h2>
            <div className={cn("relative mt-2 max-w-prose whitespace-pre-line leading-relaxed",
                               longDescription && !showFull && "max-h-80 overflow-hidden")}>
              {job.description}
              {longDescription && !showFull && (
                <div className="absolute inset-x-0 bottom-0 h-24 bg-gradient-to-t from-background" />
              )}
            </div>
            {longDescription && (
              <Button variant="link" className="px-0" onClick={() => setShowFull(!showFull)}>
                {showFull ? "Réduire" : "Lire toute la description"}
              </Button>
            )}
          </section>
        </article>

        <aside className="order-first lg:order-none lg:sticky lg:top-20 lg:self-start">
          <div className="rounded-lg border bg-card p-6">
            {job.match_detail ? <MatchPanel m={job.match_detail} /> : <p>Score indisponible.</p>}
          </div>
        </aside>
      </div>
    </div>
  );
}
