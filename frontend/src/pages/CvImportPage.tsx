import { FileText, UploadCloud } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { api } from "@/api/client";
import type { CVDraft, Profile } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useCvParse, useProfileMutation } from "@/hooks/queries";
import { LEVEL_LABEL, formatPeriod } from "@/lib/labels";
import { cn } from "@/lib/utils";

const PERSONAL_FIELDS: [keyof Profile, string][] = [
  ["first_name", "Prénom"], ["last_name", "Nom"], ["email", "E-mail"], ["phone", "Téléphone"],
  ["city", "Ville"], ["country", "Pays"], ["headline", "Titre professionnel"], ["linkedin_url", "LinkedIn"],
];
type ListKey = "skills" | "experiences" | "education" | "certificates" | "languages";

function Dropzone({ onFile, pending }: { onFile: (f: File) => void; pending: boolean }) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    const f = e.dataTransfer.files[0];
    if (f) onFile(f);
  };
  return (
    <button type="button" onClick={() => input.current?.click()} disabled={pending}
            onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={onDrop}
            className={cn("flex w-full flex-col items-center rounded-lg border-2 border-dashed bg-card px-6 py-16 text-center transition-colors",
                          over ? "border-primary bg-accent" : "hover:border-primary/60")}>
      {pending ? (
        <>
          <FileText className="size-8 animate-pulse text-primary" />
          <p className="mt-4 font-medium">Lecture de ton CV…</p>
          <p className="mt-1 text-sm text-muted-foreground">L'analyse par l'IA prend en général 5 à 20 secondes.</p>
        </>
      ) : (
        <>
          <UploadCloud className="size-8 text-primary" />
          <p className="mt-4 font-medium">Dépose ton CV ici, ou clique pour le choisir</p>
          <p className="mt-1 text-sm text-muted-foreground">PDF, DOCX ou ODT, 10 Mo maximum</p>
        </>
      )}
      <input ref={input} type="file" accept=".pdf,.docx,.odt" className="hidden"
             onChange={(e) => e.target.files?.[0] && onFile(e.target.files[0])} />
    </button>
  );
}

function ReviewList<T>({ title, items, selected, toggle, render }: {
  title: string; items: T[]; selected: Set<number>; toggle: (i: number) => void; render: (t: T) => React.ReactNode;
}) {
  if (!items.length) return null;
  return (
    <section>
      <h2 className="font-semibold">{title} <span className="tabular font-normal text-muted-foreground">({selected.size}/{items.length})</span></h2>
      <ul className="mt-2 divide-y rounded-lg border bg-card">
        {items.map((item, i) => (
          <li key={i}>
            <label className="flex cursor-pointer gap-3 px-4 py-3">
              <Checkbox className="mt-0.5" checked={selected.has(i)} onCheckedChange={() => toggle(i)} />
              <div className="min-w-0 text-sm">{render(item)}</div>
            </label>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Review({ draft, onRestart }: { draft: CVDraft; onRestart: () => void }) {
  const navigate = useNavigate();
  const [personal, setPersonal] = useState(draft.personal);
  const [overwrite, setOverwrite] = useState(false);
  const all = (n: number) => new Set(Array.from({ length: n }, (_, i) => i));
  const [sel, setSel] = useState<Record<ListKey, Set<number>>>({
    skills: all(draft.skills.length), experiences: all(draft.experiences.length),
    education: all(draft.education.length), certificates: all(draft.certificates.length),
    languages: all(draft.languages.length),
  });
  const toggle = (k: ListKey) => (i: number) =>
    setSel((s) => {
      const next = new Set(s[k]);
      if (next.has(i)) next.delete(i);
      else next.add(i);
      return { ...s, [k]: next };
    });
  const pick = <T,>(k: ListKey, items: T[]) => items.filter((_, i) => sel[k].has(i));

  const apply = useProfileMutation(() => api("/cv/apply", {
    method: "POST",
    json: {
      personal, overwrite_personal: overwrite,
      skills: pick("skills", draft.skills), experiences: pick("experiences", draft.experiences),
      education: pick("education", draft.education), certificates: pick("certificates", draft.certificates),
      languages: pick("languages", draft.languages),
    },
  }));

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-semibold">Vérifie ce qui a été lu</h1>
        <p className="mt-1 text-muted-foreground">
          Rien n'est enregistré tant que tu n'as pas validé. Décoche ce qui est faux, corrige les champs si besoin.
        </p>
        {draft.warnings.map((w) => (
          <p key={w} className="mt-4 rounded-lg border border-saffron/60 bg-saffron/10 px-4 py-3 text-sm">{w}</p>
        ))}
      </div>

      <section>
        <h2 className="font-semibold">Informations personnelles</h2>
        <div className="mt-3 grid gap-4 sm:grid-cols-2">
          {PERSONAL_FIELDS.map(([k, label]) => (
            <div key={k} className="space-y-1.5">
              <Label htmlFor={`cv-${k}`}>{label}</Label>
              <Input id={`cv-${k}`} value={String(personal[k] ?? "")}
                     onChange={(e) => setPersonal({ ...personal, [k]: e.target.value })} />
            </div>
          ))}
        </div>
        <label className="mt-4 flex items-center gap-2 text-sm">
          <Checkbox checked={overwrite} onCheckedChange={(v) => setOverwrite(Boolean(v))} />
          Remplacer aussi les informations déjà présentes dans mon profil
        </label>
      </section>

      <ReviewList title="Compétences" items={draft.skills} selected={sel.skills} toggle={toggle("skills")}
        render={(s) => <span><span className="font-medium">{s.name}</span><span className="text-muted-foreground">, {LEVEL_LABEL[s.level].toLowerCase()}</span></span>} />
      <ReviewList title="Expériences" items={draft.experiences} selected={sel.experiences} toggle={toggle("experiences")}
        render={(e) => (
          <>
            <p className="font-medium">{e.title}{e.company && `, ${e.company}`}</p>
            <p className="text-muted-foreground">{formatPeriod(e.start_date, e.end_date, e.current)}</p>
            {e.description && <p className="mt-1 line-clamp-2">{e.description}</p>}
          </>
        )} />
      <ReviewList title="Formation" items={draft.education} selected={sel.education} toggle={toggle("education")}
        render={(e) => (
          <>
            <p className="font-medium">{[e.degree, e.field].filter(Boolean).join(", ") || e.school}</p>
            <p className="text-muted-foreground">{[e.school, formatPeriod(e.start_date, e.end_date, e.current)].filter(Boolean).join(", ")}</p>
          </>
        )} />
      <ReviewList title="Certificats" items={draft.certificates} selected={sel.certificates} toggle={toggle("certificates")}
        render={(c) => <p><span className="font-medium">{c.name}</span>{c.issuer && <span className="text-muted-foreground">, {c.issuer}</span>}</p>} />
      <ReviewList title="Langues" items={draft.languages} selected={sel.languages} toggle={toggle("languages")}
        render={(l) => <p><span className="font-medium">{l.name}</span>{l.level && <span className="text-muted-foreground">, {l.level}</span>}</p>} />

      <div className="sticky bottom-0 -mx-6 flex flex-wrap items-center gap-3 border-t bg-background/95 px-6 py-4 backdrop-blur">
        <Button disabled={apply.isPending}
                onClick={() => apply.mutate(undefined, {
                  onSuccess: () => { toast.success("Profil mis à jour depuis ton CV"); navigate("/profil"); },
                })}>
          {apply.isPending ? "Enregistrement…" : "Ajouter à mon profil"}
        </Button>
        <Button variant="ghost" onClick={onRestart}>Choisir un autre fichier</Button>
        {apply.error && <p role="alert" className="text-sm text-destructive">{apply.error.message}</p>}
      </div>
    </div>
  );
}

export default function CvImportPage() {
  const parse = useCvParse();
  if (parse.data) return <div className="mx-auto max-w-3xl"><Review draft={parse.data} onRestart={() => parse.reset()} /></div>;
  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="text-3xl font-semibold">Importer ton CV</h1>
      <p className="mt-1 text-muted-foreground">
        On en extrait tes coordonnées, compétences, expériences et formations. Tu vérifies tout avant l'enregistrement.
      </p>
      <div className="mt-8"><Dropzone onFile={(f) => parse.mutate(f)} pending={parse.isPending} /></div>
      {parse.error && <p role="alert" className="mt-4 text-sm text-destructive">{parse.error.message}</p>}
      <p className="mt-6 text-sm text-muted-foreground">
        Tu préfères tout saisir à la main ? <Link to="/profil" className="text-primary underline-offset-4 hover:underline">Remplir mon profil</Link>
      </p>
    </div>
  );
}
