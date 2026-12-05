import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { api } from "@/api/client";
import type { JobDetail } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useSources } from "@/hooks/queries";

export function ImportJobDialog({ trigger }: { trigger: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const qc = useQueryClient();
  const mutation = useMutation({
    mutationFn: (body: Record<string, string>) => api<JobDetail>("/jobs/import", { method: "POST", json: body }),
    onSuccess: (job) => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      setOpen(false);
      toast.success("Offre importée et analysée");
      navigate(`/offres/${job.id}`);
    },
  });
  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    mutation.mutate(Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>);
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Importer une offre</DialogTitle>
          <DialogDescription>
            Copie le texte d'une offre vue sur n'importe quel site (Rekrute, LinkedIn, site d'entreprise…) et colle-le
            ici. Elle sera analysée et comparée à ton profil. Elle reste visible par toi seul.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5"><Label htmlFor="ij-title">Intitulé</Label><Input id="ij-title" name="title" placeholder="Facultatif" /></div>
            <div className="space-y-1.5"><Label htmlFor="ij-company">Entreprise</Label><Input id="ij-company" name="company" placeholder="Facultatif" /></div>
            <div className="space-y-1.5"><Label htmlFor="ij-location">Ville</Label><Input id="ij-location" name="location" placeholder="Facultatif" /></div>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="ij-text">Texte de l'offre</Label>
            <Textarea id="ij-text" name="text" required minLength={50} rows={10}
                      placeholder="Colle ici la description complète : missions, profil recherché, compétences…" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="ij-url">Lien de l'offre</Label>
            <Input id="ij-url" name="url" type="url" placeholder="https://… (facultatif, pour postuler plus tard)" />
          </div>
          {mutation.error && <p role="alert" className="text-sm text-destructive">{mutation.error.message}</p>}
          <DialogFooter>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? "Analyse en cours…" : "Importer et analyser"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

type SyncReport = Record<string, { fetched?: number; created?: number; duplicates?: number; error?: string; skipped?: string }>;

export function SyncJobsDialog({ trigger }: { trigger: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const { data: sources } = useSources();
  const [selected, setSelected] = useState<string[] | null>(null);
  const qc = useQueryClient();
  const available = (sources ?? []).filter((s) => s.name !== "manual");
  const chosen = selected ?? available.filter((s) => s.available).map((s) => s.name);

  const mutation = useMutation({
    mutationFn: (body: { query: string; sources: string[] }) => api<SyncReport>("/jobs/sync", { method: "POST", json: body }),
    onSuccess: (report) => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      const created = Object.values(report).reduce((n, r) => n + (r.created ?? 0), 0);
      const failed = Object.entries(report).filter(([, r]) => r.error);
      if (failed.length)
        toast.warning(`${created} nouvelle(s) offre(s). Source(s) en échec :`, {
          description: failed.map(([k, r]) => `${k} : ${r.error}`).join("\n"),
          duration: 20_000,
        });
      else toast.success(created ? `${created} nouvelles offres ajoutées` : "Aucune nouvelle offre pour cette recherche");
      setOpen(false);
    },
  });

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Chercher de nouvelles offres</DialogTitle>
          <DialogDescription>
            Les offres sont récupérées depuis des API publiques qui autorisent cet usage, puis dédoublonnées.
          </DialogDescription>
        </DialogHeader>
        <form
          className="space-y-5"
          onSubmit={(e) => {
            e.preventDefault();
            mutation.mutate({ query: String(new FormData(e.currentTarget).get("query") ?? ""), sources: chosen });
          }}
        >
          <div className="space-y-1.5">
            <Label htmlFor="sync-q">Mots-clés</Label>
            <Input id="sync-q" name="query" placeholder="ex. data analyst, react, comptable" />
          </div>
          <fieldset className="space-y-2.5">
            <legend className="mb-2 text-sm font-medium">Sources</legend>
            {available.map((s) => (
              <label key={s.name} className="flex items-center gap-3 text-sm">
                <Checkbox
                  checked={chosen.includes(s.name)}
                  disabled={!s.available}
                  onCheckedChange={(v) =>
                    setSelected(v ? [...chosen, s.name] : chosen.filter((n) => n !== s.name))}
                />
                <span className={s.available ? "" : "text-muted-foreground"}>{s.label}</span>
                <span className="ml-auto tabular text-xs text-muted-foreground">
                  {s.available ? `${s.count} en base` : "clé API à configurer"}
                </span>
              </label>
            ))}
          </fieldset>
          {mutation.error && <p role="alert" className="text-sm text-destructive">{mutation.error.message}</p>}
          <DialogFooter>
            <Button type="submit" disabled={mutation.isPending || chosen.length === 0}>
              {mutation.isPending ? "Récupération… (jusqu'à une minute)" : "Récupérer les offres"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
