import { FileUp } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";

import type { Certificate, Education, Experience, Profile } from "@/api/types";
import { ItemSection, type Field } from "@/components/app/ItemSection";
import { SkillsSection } from "@/components/app/SkillsSection";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useProfile, useUpdateProfile } from "@/hooks/queries";
import { EDU_LEVELS, formatMonth, formatPeriod } from "@/lib/labels";

const list = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);
const LANG_LEVEL = /\s+(A1|A2|B1|B2|C1|C2|natif|native|courant|bilingue)$/i;
const parseLanguages = (s: string) =>
  list(s).map((entry) => {
    const m = entry.match(LANG_LEVEL);
    return m ? { name: entry.replace(LANG_LEVEL, ""), level: m[1] } : { name: entry, level: "" };
  });
const formatLanguages = (l: Profile["languages"]) => l.map((x) => `${x.name}${x.level ? ` ${x.level}` : ""}`).join(", ");

function TextField({ name, label, value, onChange, ...rest }: {
  name: keyof Profile; label: string; value: string; onChange: (k: keyof Profile, v: string) => void;
  type?: string; placeholder?: string; hint?: string;
}) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={`p-${name}`}>{label}</Label>
      <Input id={`p-${name}`} value={value} onChange={(e) => onChange(name, e.target.value)}
             type={rest.type} placeholder={rest.placeholder} />
      {rest.hint && <p className="text-xs text-muted-foreground">{rest.hint}</p>}
    </div>
  );
}

function ProfileForm({ initial }: { initial: Profile }) {
  const [p, setP] = useState(initial);
  const [lists, setLists] = useState({
    desired_titles: initial.desired_titles.join(", "),
    desired_locations: initial.desired_locations.join(", "),
    contract_types: initial.contract_types.join(", "),
    languages: formatLanguages(initial.languages),
  });
  useEffect(() => setP(initial), [initial]);
  const save = useUpdateProfile();
  const set = (k: keyof Profile, v: string) => setP((prev) => ({ ...prev, [k]: v }));

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate({
      ...p,
      desired_titles: list(lists.desired_titles),
      desired_locations: list(lists.desired_locations),
      contract_types: list(lists.contract_types),
      languages: parseLanguages(lists.languages),
    }, { onSuccess: () => toast.success("Profil enregistré") });
  };

  return (
    <form onSubmit={onSubmit} className="space-y-10">
      <section>
        <h2 className="text-xl font-semibold">Informations</h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <TextField name="first_name" label="Prénom" value={p.first_name} onChange={set} />
          <TextField name="last_name" label="Nom" value={p.last_name} onChange={set} />
          <TextField name="email" label="E-mail de contact" type="email" value={p.email} onChange={set} />
          <TextField name="phone" label="Téléphone" value={p.phone} onChange={set} placeholder="+212 6 …" />
          <TextField name="city" label="Ville" value={p.city} onChange={set} />
          <TextField name="country" label="Pays" value={p.country} onChange={set} />
          <TextField name="linkedin_url" label="LinkedIn" value={p.linkedin_url} onChange={set} />
          <TextField name="portfolio_url" label="Portfolio ou GitHub" value={p.portfolio_url} onChange={set} />
          <div className="sm:col-span-2">
            <TextField name="headline" label="Titre professionnel" value={p.headline} onChange={set}
                       placeholder="ex. Ingénieur data, Développeur full stack" />
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="p-summary">Résumé</Label>
            <Textarea id="p-summary" rows={4} value={p.summary} onChange={(e) => set("summary", e.target.value)}
                      placeholder="Quelques phrases sur ton parcours et ce que tu sais faire." />
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="p-langs">Langues</Label>
            <Input id="p-langs" value={lists.languages} onChange={(e) => setLists({ ...lists, languages: e.target.value })}
                   placeholder="Arabe natif, Français C1, Anglais B2" />
          </div>
        </div>
      </section>

      <section>
        <h2 className="text-xl font-semibold">Ce que tu recherches</h2>
        <p className="mt-1 text-sm text-muted-foreground">Utilisé pour le critère « Poste visé » et « Localisation » du score.</p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="p-titles">Postes visés</Label>
            <Input id="p-titles" value={lists.desired_titles} placeholder="Data Analyst, Data Scientist"
                   onChange={(e) => setLists({ ...lists, desired_titles: e.target.value })} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="p-locs">Villes ou pays</Label>
            <Input id="p-locs" value={lists.desired_locations} placeholder="Casablanca, Rabat, France"
                   onChange={(e) => setLists({ ...lists, desired_locations: e.target.value })} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="p-remote">Mode de travail</Label>
            <select id="p-remote" value={p.remote_preference}
                    onChange={(e) => setP({ ...p, remote_preference: e.target.value as Profile["remote_preference"] })}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
              <option value="any">Indifférent</option>
              <option value="onsite">Sur site</option>
              <option value="hybrid">Hybride</option>
              <option value="remote">Télétravail</option>
            </select>
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="p-contracts">Types de contrat</Label>
            <Input id="p-contracts" value={lists.contract_types} placeholder="CDI, Stage, Freelance"
                   onChange={(e) => setLists({ ...lists, contract_types: e.target.value })} />
          </div>
        </div>
      </section>

      <div className="flex items-center gap-3">
        <Button type="submit" disabled={save.isPending}>{save.isPending ? "Enregistrement…" : "Enregistrer le profil"}</Button>
        {save.error && <p role="alert" className="text-sm text-destructive">{save.error.message}</p>}
      </div>
    </form>
  );
}

const EXPERIENCE_FIELDS: Field[] = [
  { name: "title", label: "Poste", required: true },
  { name: "company", label: "Entreprise", half: true },
  { name: "location", label: "Lieu", half: true },
  { name: "start_date", label: "Début", type: "month", half: true },
  { name: "end_date", label: "Fin", type: "month", half: true },
  { name: "description", label: "Description", type: "textarea", placeholder: "Missions, outils utilisés, résultats…" },
];
const EDUCATION_FIELDS: Field[] = [
  { name: "school", label: "Établissement", required: true },
  { name: "degree", label: "Diplôme", half: true, placeholder: "ex. Master, Licence, DUT" },
  { name: "field", label: "Domaine", half: true },
  { name: "level", label: "Niveau", type: "select", half: true,
    options: EDU_LEVELS.map((l) => ({ value: l, label: l || "Non précisé" })) },
  { name: "grade", label: "Mention", half: true },
  { name: "start_date", label: "Début", type: "month", half: true },
  { name: "end_date", label: "Fin", type: "month", half: true },
  { name: "description", label: "Projets marquants", type: "textarea" },
];
const CERTIFICATE_FIELDS: Field[] = [
  { name: "name", label: "Certificat", required: true },
  { name: "issuer", label: "Organisme", half: true },
  { name: "url", label: "Lien de vérification", type: "url", half: true },
  { name: "issued_date", label: "Obtenu en", type: "month", half: true },
  { name: "expiry_date", label: "Expire en", type: "month", half: true },
];

export default function ProfilePage() {
  const { data, isLoading } = useProfile();
  if (isLoading || !data) return <div className="mx-auto max-w-3xl space-y-4"><Skeleton className="h-24" /><Skeleton className="h-96" /></div>;
  const { profile: p } = data;
  const name = [p.first_name, p.last_name].filter(Boolean).join(" ");

  return (
    <div className="mx-auto max-w-3xl space-y-14">
      <header className="flex flex-wrap items-start justify-between gap-6">
        <div>
          <h1 className="text-3xl font-semibold">{name || "Mon profil"}</h1>
          {p.headline && <p className="mt-1 text-lg text-muted-foreground">{p.headline}</p>}
          <div className="mt-4 flex items-center gap-3">
            <div className="h-1.5 w-40 overflow-hidden rounded-full bg-muted">
              <div className="h-full bg-primary" style={{ width: `${data.completeness}%` }} />
            </div>
            <span className="text-sm text-muted-foreground">
              Profil complet à {data.completeness} %
              {data.years_of_experience > 0 && `, ${data.years_of_experience.toLocaleString("fr-FR")} an(s) d'expérience`}
            </span>
          </div>
        </div>
        <Button asChild variant="outline"><Link to="/profil/import-cv"><FileUp />Importer mon CV</Link></Button>
      </header>

      <ProfileForm initial={p} />
      <SkillsSection skills={data.skills} />

      <ItemSection<Experience> title="Expériences" endpoint="experiences" items={data.experiences}
        fields={EXPERIENCE_FIELDS} hasCurrent addLabel="Ajouter une expérience"
        emptyText="Aucune expérience. Stages et projets comptent aussi."
        render={(e) => (
          <>
            <p className="font-medium">{e.title}{e.company && <span className="font-normal text-muted-foreground">, {e.company}</span>}</p>
            <p className="text-sm text-muted-foreground">{[formatPeriod(e.start_date, e.end_date, e.current), e.location].filter(Boolean).join(", ")}</p>
            {e.description && <p className="mt-2 line-clamp-3 whitespace-pre-line text-sm">{e.description}</p>}
          </>
        )} />

      <ItemSection<Education> title="Formation" endpoint="education" items={data.education}
        fields={EDUCATION_FIELDS} hasCurrent addLabel="Ajouter une formation" emptyText="Aucune formation renseignée."
        render={(e) => (
          <>
            <p className="font-medium">{[e.degree, e.field].filter(Boolean).join(", ") || e.school}</p>
            <p className="text-sm text-muted-foreground">
              {[e.degree || e.field ? e.school : "", e.level, formatPeriod(e.start_date, e.end_date, e.current), e.grade].filter(Boolean).join(", ")}
            </p>
          </>
        )} />

      <ItemSection<Certificate> title="Certificats" endpoint="certificates" items={data.certificates}
        fields={CERTIFICATE_FIELDS} addLabel="Ajouter un certificat" emptyText="Aucun certificat renseigné."
        render={(c) => (
          <>
            <p className="font-medium">{c.name}</p>
            <p className="text-sm text-muted-foreground">{[c.issuer, c.issued_date && `obtenu en ${formatMonth(c.issued_date)}`,
                c.expiry_date && `expire en ${formatMonth(c.expiry_date)}`].filter(Boolean).join(", ")}</p>
          </>
        )} />
    </div>
  );
}
