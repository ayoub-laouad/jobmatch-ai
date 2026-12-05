import { ClipboardPaste, RefreshCw, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import type { JobCard } from "@/api/types";
import { ImportJobDialog, SyncJobsDialog } from "@/components/app/JobDialogs";
import { ScoreNumber } from "@/components/app/Score";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useJobs, useProfile } from "@/hooks/queries";
import { REMOTE_LABEL, SOURCE_LABEL, relativeDate } from "@/lib/labels";

function useDebounced<T>(value: T, ms = 350) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

function JobRow({ job }: { job: JobCard }) {
  const meta = [job.company, job.location, REMOTE_LABEL[job.remote], job.contract_type].filter(Boolean);
  return (
    <li>
      <Link to={`/offres/${job.id}`}
            className="grid grid-cols-[4.5rem_1fr] gap-5 rounded-lg px-4 py-5 transition-colors hover:bg-card focus-visible:bg-card sm:grid-cols-[5rem_1fr_auto]">
        <div className="pt-0.5">{job.match && <ScoreNumber score={job.match.score} band={job.match.band} />}</div>
        <div className="min-w-0">
          <h3 className="truncate text-[17px] font-medium">{job.title}</h3>
          <p className="mt-0.5 text-sm text-muted-foreground">{meta.join(", ")}</p>
          {job.required_skills.length > 0 && (
            <p className="mt-2 line-clamp-1 text-sm">{job.required_skills.slice(0, 7).join(", ")}</p>
          )}
          {job.match && job.match.missing_count > 0 && (
            <p className="mt-1 text-sm text-muted-foreground">
              Il te manque : <span className="text-foreground">{job.match.top_missing.join(", ")}</span>
              {job.match.missing_count > 3 && ` et ${job.match.missing_count - 3} autre(s)`}
            </p>
          )}
        </div>
        <div className="hidden text-right text-xs text-muted-foreground sm:block">
          <p>{relativeDate(job.published_at ?? job.created_at)}</p>
          <p className="mt-1">{SOURCE_LABEL[job.source] ?? job.source}</p>
        </div>
      </Link>
    </li>
  );
}

export default function JobsPage() {
  const [q, setQ] = useState("");
  const [remote, setRemote] = useState("all");
  const [sort, setSort] = useState("score");
  const [minScore, setMinScore] = useState("0");
  const [page, setPage] = useState(1);
  const debouncedQ = useDebounced(q);
  useEffect(() => setPage(1), [debouncedQ, remote, sort, minScore]);

  const { data, isLoading, isFetching, error } = useJobs({
    q: debouncedQ, remote: remote === "all" ? "" : remote, sort, min_score: Number(minScore), page, page_size: 20,
  });
  const { data: profile } = useProfile();
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;
  const filtersActive = Boolean(debouncedQ) || remote !== "all" || minScore !== "0";

  return (
    <div className="mx-auto max-w-4xl">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">Offres pour toi</h1>
          <p className="mt-1 text-muted-foreground">
            {data ? `${data.total} offre${data.total > 1 ? "s" : ""}, classées par correspondance avec ton profil` : " "}
          </p>
        </div>
        <div className="flex gap-2">
          <ImportJobDialog trigger={<Button variant="outline"><ClipboardPaste />Importer une offre</Button>} />
          <SyncJobsDialog trigger={<Button><RefreshCw />Chercher des offres</Button>} />
        </div>
      </div>

      {profile && profile.completeness < 50 && (
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-saffron/60 bg-saffron/10 px-4 py-3 text-sm">
          <span>Ton profil est complet à {profile.completeness} %. Les scores seront plus justes avec ton CV.</span>
          <Button asChild size="sm" variant="outline"><Link to="/profil/import-cv">Importer mon CV</Link></Button>
        </div>
      )}

      <div className="mt-8 flex flex-wrap gap-3">
        <div className="relative min-w-56 flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Poste, entreprise, compétence, ville"
                 className="pl-9" aria-label="Rechercher" />
        </div>
        <Select value={remote} onValueChange={setRemote}>
          <SelectTrigger className="w-40" aria-label="Mode de travail"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Tous les modes</SelectItem>
            <SelectItem value="remote">Télétravail</SelectItem>
            <SelectItem value="hybrid">Hybride</SelectItem>
            <SelectItem value="onsite">Sur site</SelectItem>
          </SelectContent>
        </Select>
        <Select value={minScore} onValueChange={setMinScore}>
          <SelectTrigger className="w-40" aria-label="Score minimum"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="0">Tous les scores</SelectItem>
            <SelectItem value="40">40 % et plus</SelectItem>
            <SelectItem value="70">Plus de 70 %</SelectItem>
          </SelectContent>
        </Select>
        <Select value={sort} onValueChange={setSort}>
          <SelectTrigger className="w-44" aria-label="Tri"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="score">Meilleur score</SelectItem>
            <SelectItem value="date">Plus récentes</SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div className="mt-4" aria-busy={isFetching}>
        {error && <p role="alert" className="py-10 text-center text-destructive">{error.message}</p>}
        {isLoading && (
          <div className="space-y-6 px-4 py-6">
            {Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-16 w-full" />)}
          </div>
        )}
        {data && data.items.length === 0 && (
          <div className="rounded-lg border border-dashed px-6 py-14 text-center">
            {filtersActive ? (
              <>
                <p className="font-medium">Aucune offre ne correspond à ces filtres.</p>
                <p className="mt-1 text-sm text-muted-foreground">Élargis la recherche ou baisse le score minimum.</p>
              </>
            ) : (
              <>
                <p className="font-medium">Pas encore d'offres.</p>
                <p className="mx-auto mt-1 max-w-md text-sm text-muted-foreground">
                  Récupère des offres depuis les sources publiques, ou importe une offre que tu as repérée ailleurs.
                </p>
                <div className="mt-5 flex justify-center gap-2">
                  <ImportJobDialog trigger={<Button variant="outline">Importer une offre</Button>} />
                  <SyncJobsDialog trigger={<Button>Chercher des offres</Button>} />
                </div>
              </>
            )}
          </div>
        )}
        {data && data.items.length > 0 && (
          <ul className={`divide-y transition-opacity ${isFetching ? "opacity-60" : ""}`}>
            {data.items.map((job) => <JobRow key={job.id} job={job} />)}
          </ul>
        )}
        {data && pages > 1 && (
          <nav className="mt-6 flex items-center justify-center gap-3 text-sm" aria-label="Pagination">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Précédentes</Button>
            <span className="tabular text-muted-foreground">Page {page} sur {pages}</span>
            <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Suivantes</Button>
          </nav>
        )}
      </div>
    </div>
  );
}
