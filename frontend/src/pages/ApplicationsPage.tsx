import { useState } from "react";
import { Link } from "react-router-dom";

import type { ApplicationSummary } from "@/api/types";
import { ScoreNumber } from "@/components/app/Score";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useApplications } from "@/hooks/queries";
import { STATUS_DOT, STATUS_LABEL, STATUS_ORDER, formatDate, relativeDate } from "@/lib/labels";
import { cn } from "@/lib/utils";

function Row({ a }: { a: ApplicationSummary }) {
  const when = a.sent_at
    ? `Envoyée le ${formatDate(a.sent_at)}${a.sent_via === "email" ? " par e-mail" : ""}`
    : `Modifiée ${relativeDate(a.updated_at)}`;
  return (
    <li>
      <Link to={`/candidatures/${a.id}`}
            className="grid grid-cols-[4.5rem_1fr] gap-5 rounded-lg px-4 py-4 transition-colors hover:bg-card sm:grid-cols-[5rem_1fr_auto]">
        <div className="pt-0.5">{a.score !== null && a.band && <ScoreNumber score={a.score} band={a.band} />}</div>
        <div className="min-w-0">
          <h3 className="truncate text-[17px] font-medium">{a.job.title}</h3>
          <p className="mt-0.5 text-sm text-muted-foreground">{[a.job.company, a.job.location].filter(Boolean).join(", ")}</p>
          <p className="mt-1.5 text-sm text-muted-foreground">{when}</p>
        </div>
        <div className="col-span-2 flex flex-wrap items-center gap-2 sm:col-span-1 sm:flex-col sm:items-end">
          <span className="inline-flex items-center gap-2 text-sm">
            <span className={cn("size-2 rounded-full", STATUS_DOT[a.status])} />{STATUS_LABEL[a.status]}
          </span>
          {a.follow_up_due && (
            <span className="rounded-md bg-saffron/15 px-2 py-0.5 text-xs font-medium text-foreground">À relancer</span>
          )}
        </div>
      </Link>
    </li>
  );
}

export default function ApplicationsPage() {
  const { data, isLoading } = useApplications();
  const [filter, setFilter] = useState<string>("all");
  const counts = Object.fromEntries(STATUS_ORDER.map((s) => [s, data?.filter((a) => a.status === s).length ?? 0]));
  const due = data?.filter((a) => a.follow_up_due).length ?? 0;
  const items = (data ?? []).filter((a) => filter === "all" || (filter === "due" ? a.follow_up_due : a.status === filter));

  return (
    <div className="mx-auto max-w-4xl">
      <h1 className="text-3xl font-semibold">Candidatures</h1>
      <p className="mt-1 text-muted-foreground">
        Chaque candidature a son dossier : CV adapté, lettre et réponses. Suis-les jusqu'à la réponse.
      </p>

      {data && data.length > 0 && (
        <div className="mt-8 flex flex-wrap gap-2" role="tablist" aria-label="Filtrer par statut">
          {[["all", "Toutes", data.length] as const, ...(due ? [["due", "À relancer", due] as const] : []),
            ...STATUS_ORDER.filter((s) => counts[s]).map((s) => [s, STATUS_LABEL[s], counts[s]] as const)].map(([key, label, n]) => (
            <button key={key} role="tab" aria-selected={filter === key} onClick={() => setFilter(key)}
                    className={cn("rounded-md border px-3 py-1.5 text-sm transition-colors",
                                  filter === key ? "border-primary bg-accent text-accent-foreground" : "bg-card hover:border-foreground/30")}>
              {label} <span className="tabular text-muted-foreground">{n}</span>
            </button>
          ))}
        </div>
      )}

      <div className="mt-4">
        {isLoading && <div className="space-y-4 py-4">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-16" />)}</div>}
        {data && data.length === 0 && (
          <div className="rounded-lg border border-dashed px-6 py-14 text-center">
            <p className="font-medium">Aucune candidature pour l'instant.</p>
            <p className="mx-auto mt-1 max-w-md text-sm text-muted-foreground">
              Ouvre une offre et clique sur « Préparer ma candidature » : le CV adapté, la lettre et les réponses
              sont générés en quelques secondes.
            </p>
            <Button asChild className="mt-5"><Link to="/">Voir les offres</Link></Button>
          </div>
        )}
        {items.length > 0 && <ul className="divide-y">{items.map((a) => <Row key={a.id} a={a} />)}</ul>}
      </div>
    </div>
  );
}
