import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { api } from "@/api/client";
import type { InterviewSession } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { keys, useInterviews } from "@/hooks/queries";
import { formatDate } from "@/lib/labels";
import { cn } from "@/lib/utils";

const scoreColor = (s: number) => (s > 70 ? "text-strong" : s >= 40 ? "text-medium" : "text-weak");

export default function InterviewsPage() {
  const { data, isLoading } = useInterviews();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [count, setCount] = useState(6);
  const start = useMutation({
    mutationFn: (body: Record<string, unknown>) => api<InterviewSession>("/interviews", { method: "POST", json: body }),
    onSuccess: (s) => {
      qc.setQueryData(keys.interview(s.id), s);
      qc.invalidateQueries({ queryKey: keys.interviews });
      if (s.warning) toast.warning(s.warning);
      navigate(`/entretiens/${s.id}`);
    },
    onError: (e) => toast.error(e.message),
  });
  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    start.mutate({ role: f.get("role"), company: f.get("company"), language: f.get("language"),
                   interviewer: f.get("interviewer"), count });
  };

  return (
    <div className="mx-auto max-w-4xl">
      <h1 className="text-3xl font-semibold">Entretiens</h1>
      <p className="mt-1 max-w-2xl text-muted-foreground">
        Entraîne-toi comme en vrai : le recruteur pose ses questions à voix haute, tu réponds au micro, il réagit et
        relance si besoin. Tu peux aussi répondre à l'écrit. Chaque réponse est notée, avec ce qu'il manque et une
        meilleure formulation.
      </p>

      <form onSubmit={onSubmit} className="mt-8 rounded-lg border bg-card p-5">
        <h2 className="font-semibold">Nouvelle simulation</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Pour une offre précise, lance-la depuis la page de l'offre : les questions s'appuieront sur son contenu.
        </p>
        <div className="mt-4 grid gap-4 sm:grid-cols-[2fr_1.5fr_1.2fr_1fr]">
          <div className="space-y-1.5"><Label htmlFor="role">Poste visé</Label><Input id="role" name="role" required placeholder="ex. Data Analyst junior" /></div>
          <div className="space-y-1.5"><Label htmlFor="company">Entreprise</Label><Input id="company" name="company" placeholder="Facultatif" /></div>
          <div className="space-y-1.5">
            <Label htmlFor="interviewer">Type d'entretien</Label>
            <select id="interviewer" name="interviewer" defaultValue="mixed" className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
              <option value="hr">RH</option><option value="tech">Technique</option><option value="mixed">RH et technique</option>
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="language">Langue</Label>
            <select id="language" name="language" className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
              <option value="fr">Français</option><option value="en">Anglais</option>
            </select>
          </div>
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-4">
          <label className="flex items-center gap-3 text-sm">
            Questions
            <input type="range" min={3} max={10} value={count} onChange={(e) => setCount(Number(e.target.value))} className="accent-primary" />
            <span className="tabular w-5">{count}</span>
          </label>
          <Button type="submit" disabled={start.isPending} className="ml-auto">
            {start.isPending ? "Préparation des questions…" : "Commencer l'entretien"}
          </Button>
        </div>
      </form>

      <h2 className="mt-12 text-xl font-semibold">Historique</h2>
      {isLoading && <Skeleton className="mt-4 h-24" />}
      {data && data.length === 0 && <p className="mt-2 text-sm text-muted-foreground">Aucune simulation pour l'instant.</p>}
      {data && data.length > 0 && (
        <ul className="mt-3 divide-y">
          {data.map((s) => (
            <li key={s.id}>
              <Link to={`/entretiens/${s.id}`} className="grid grid-cols-[4.5rem_1fr_auto] items-center gap-5 rounded-lg px-4 py-4 hover:bg-card">
                <span className={cn("tabular text-2xl font-semibold", s.overall_score !== null ? scoreColor(s.overall_score) : "text-muted-foreground")}>
                  {s.overall_score !== null ? Math.round(s.overall_score) : "–"}
                </span>
                <div className="min-w-0">
                  <p className="truncate font-medium">{s.role}{s.company && `, ${s.company}`}</p>
                  <p className="text-sm text-muted-foreground">{formatDate(s.created_at)}, {s.answered}/{s.total} réponses</p>
                </div>
                <span className="text-sm text-muted-foreground">{s.status === "completed" ? "Terminé" : "En cours"}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
