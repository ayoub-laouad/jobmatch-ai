import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Copy, Download, ExternalLink, Plus, RefreshCw, Send, Trash2, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import { api, downloadFile } from "@/api/client";
import type { Application, AppStatus, QA, TailoredCV } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { keys, useApplication, useMailStatus, useProfile } from "@/hooks/queries";
import { STATUS_LABEL, STATUS_ORDER, formatDate } from "@/lib/labels";

type Part = "cv" | "letter" | "answers";

function useApplicationActions(id: number) {
  const qc = useQueryClient();
  const onDone = (a: Application) => {
    qc.setQueryData(keys.application(id), a);
    qc.invalidateQueries({ queryKey: keys.applications });
    if (a.warning) toast.warning(a.warning);
  };
  const patch = useMutation({
    mutationFn: (body: Partial<Application>) => api<Application>(`/applications/${id}`, { method: "PATCH", json: body }),
    onSuccess: onDone,
    onError: (e) => toast.error(e.message),
  });
  const regenerate = useMutation({
    mutationFn: (body: { parts: Part[]; language?: "fr" | "en" }) =>
      api<Application>(`/applications/${id}/generate`, { method: "POST", json: body }),
    onSuccess: (a) => { onDone(a); toast.success("Nouvelle version générée"); },
    onError: (e) => toast.error(e.message),
  });
  const download = async (kind: "cv" | "letter") => {
    try {
      await downloadFile(`/applications/${id}/${kind}.pdf`, `${kind}.pdf`);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  return { patch, regenerate, download, onDone };
}

type Actions = ReturnType<typeof useApplicationActions>;

function Toolbar({ dirty, onSave, saving, onRegenerate, regenerating, onDownload }: {
  dirty: boolean; onSave: () => void; saving: boolean; onRegenerate: () => void; regenerating: boolean;
  onDownload?: () => void;
}) {
  return (
    <div className="flex flex-wrap gap-2">
      <Button onClick={onSave} disabled={!dirty || saving}>{saving ? "Enregistrement…" : dirty ? "Enregistrer" : "Enregistré"}</Button>
      {onDownload && <Button variant="outline" onClick={onDownload} disabled={dirty}><Download />Télécharger le PDF</Button>}
      <Button variant="ghost" disabled={regenerating}
              onClick={() => (!dirty || confirm("Tes modifications non enregistrées seront remplacées. Continuer ?")) && onRegenerate()}>
        <RefreshCw className={regenerating ? "animate-spin" : ""} />{regenerating ? "Génération…" : "Regénérer"}
      </Button>
    </div>
  );
}

function LetterTab({ app, actions }: { app: Application; actions: Actions }) {
  const [subject, setSubject] = useState(app.email_subject);
  const [letter, setLetter] = useState(app.cover_letter);
  useEffect(() => { setSubject(app.email_subject); setLetter(app.cover_letter); }, [app.email_subject, app.cover_letter]);
  const dirty = subject !== app.email_subject || letter !== app.cover_letter;
  return (
    <div className="space-y-4">
      <div className="space-y-1.5">
        <Label htmlFor="subject">Objet</Label>
        <Input id="subject" value={subject} onChange={(e) => setSubject(e.target.value)} />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="letter">Lettre de motivation</Label>
        <Textarea id="letter" value={letter} onChange={(e) => setLetter(e.target.value)} rows={20}
                  className="text-[15px] leading-relaxed" />
        <p className="text-xs text-muted-foreground tabular">{letter.split(/\s+/).filter(Boolean).length} mots</p>
      </div>
      <Toolbar dirty={dirty} saving={actions.patch.isPending}
               onSave={() => actions.patch.mutate({ email_subject: subject, cover_letter: letter }, { onSuccess: () => toast.success("Lettre enregistrée") })}
               regenerating={actions.regenerate.isPending} onRegenerate={() => actions.regenerate.mutate({ parts: ["letter"] })}
               onDownload={() => actions.download("letter")} />
    </div>
  );
}

function CvTab({ app, actions }: { app: Application; actions: Actions }) {
  const [cv, setCv] = useState<TailoredCV>(app.tailored_cv);
  const [skills, setSkills] = useState((app.tailored_cv.skills ?? []).join(", "));
  useEffect(() => { setCv(app.tailored_cv); setSkills((app.tailored_cv.skills ?? []).join(", ")); }, [app.tailored_cv]);
  const next: TailoredCV = { ...cv, skills: skills.split(",").map((s) => s.trim()).filter(Boolean) };
  const dirty = JSON.stringify(next) !== JSON.stringify(app.tailored_cv);
  const setBullets = (i: number, text: string) =>
    setCv({ ...cv, experiences: cv.experiences?.map((e, j) => (j === i ? { ...e, bullets: text.split("\n") } : e)) });

  return (
    <div className="space-y-6">
      <p className="text-sm text-muted-foreground">
        Le CV reprend ton profil, réordonné et reformulé pour cette offre. Postes, entreprises et dates ne sont jamais
        modifiés : corrige-les dans « Mon profil ».
      </p>
      <div className="space-y-1.5">
        <Label htmlFor="cv-headline">Titre</Label>
        <Input id="cv-headline" value={cv.headline ?? ""} onChange={(e) => setCv({ ...cv, headline: e.target.value })} />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="cv-summary">Profil</Label>
        <Textarea id="cv-summary" rows={4} value={cv.summary ?? ""} onChange={(e) => setCv({ ...cv, summary: e.target.value })} />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="cv-skills">Compétences mises en avant</Label>
        <Textarea id="cv-skills" rows={2} value={skills} onChange={(e) => setSkills(e.target.value)} />
        <p className="text-xs text-muted-foreground">Séparées par des virgules, les plus importantes en premier.</p>
      </div>
      {cv.experiences?.map((e, i) => (
        <div key={e.id} className="space-y-1.5">
          <Label htmlFor={`exp-${e.id}`}>
            {e.title}{e.company && `, ${e.company}`} <span className="font-normal text-muted-foreground">{e.period}</span>
          </Label>
          <Textarea id={`exp-${e.id}`} rows={Math.max(3, e.bullets.length + 1)} value={e.bullets.join("\n")}
                    onChange={(ev) => setBullets(i, ev.target.value)} />
        </div>
      ))}
      <p className="text-xs text-muted-foreground">Une réalisation par ligne.</p>
      <Toolbar dirty={dirty} saving={actions.patch.isPending}
               onSave={() => actions.patch.mutate({
                 tailored_cv: { ...next, experiences: next.experiences?.map((e) => ({ ...e, bullets: e.bullets.filter((b) => b.trim()) })) },
               }, { onSuccess: () => toast.success("CV enregistré") })}
               regenerating={actions.regenerate.isPending} onRegenerate={() => actions.regenerate.mutate({ parts: ["cv"] })}
               onDownload={() => actions.download("cv")} />
    </div>
  );
}

function AnswersTab({ app, actions }: { app: Application; actions: Actions }) {
  const [items, setItems] = useState<QA[]>(app.answers);
  useEffect(() => setItems(app.answers), [app.answers]);
  const dirty = JSON.stringify(items) !== JSON.stringify(app.answers);
  const update = (i: number, patch: Partial<QA>) => setItems(items.map((q, j) => (j === i ? { ...q, ...patch } : q)));
  return (
    <div className="space-y-6">
      <p className="text-sm text-muted-foreground">
        Les questions qu'on retrouve souvent dans les formulaires de candidature. Ajoute celles du formulaire réel,
        puis regénère : l'IA y répondra à partir de ton profil.
      </p>
      {items.map((q, i) => (
        <div key={i} className="space-y-1.5">
          <div className="flex gap-2">
            <Input aria-label={`Question ${i + 1}`} value={q.question} onChange={(e) => update(i, { question: e.target.value })}
                   className="font-medium" />
            <Button variant="ghost" size="icon" aria-label="Copier la réponse"
                    onClick={() => navigator.clipboard.writeText(q.answer).then(() => toast.success("Réponse copiée"))}><Copy /></Button>
            <Button variant="ghost" size="icon" aria-label="Retirer la question"
                    onClick={() => setItems(items.filter((_, j) => j !== i))}><X /></Button>
          </div>
          <Textarea aria-label={`Réponse ${i + 1}`} rows={4} value={q.answer} onChange={(e) => update(i, { answer: e.target.value })} />
        </div>
      ))}
      <Button variant="outline" size="sm" onClick={() => setItems([...items, { question: "", answer: "" }])}>
        <Plus />Ajouter une question
      </Button>
      <Toolbar dirty={dirty} saving={actions.patch.isPending}
               onSave={() => actions.patch.mutate({ answers: items.filter((q) => q.question.trim()) }, { onSuccess: () => toast.success("Réponses enregistrées") })}
               regenerating={actions.regenerate.isPending}
               onRegenerate={() => api<Application>(`/applications/${app.id}`, { method: "PATCH", json: { answers: items.filter((q) => q.question.trim()) } })
                 .then(() => actions.regenerate.mutate({ parts: ["answers"] }))} />
    </div>
  );
}

function SendTab({ app, actions }: { app: Application; actions: Actions }) {
  const { data: mail } = useMailStatus();
  const { data: me } = useProfile();
  const name = [me?.profile.first_name, me?.profile.last_name].filter(Boolean).join(" ");
  const defaultBody = app.language === "fr"
    ? `Bonjour,\n\nVeuillez trouver ci-joint ma candidature au poste de ${app.job.title} : mon CV et ma lettre de motivation.\n\nJe reste à votre disposition pour un entretien.\n\nCordialement,\n${name}\n${me?.profile.phone ?? ""}`
    : `Hello,\n\nPlease find attached my application for the ${app.job.title} position: my resume and cover letter.\n\nI would be glad to discuss it in an interview.\n\nBest regards,\n${name}\n${me?.profile.phone ?? ""}`;
  const [to, setTo] = useState(app.contact_email);
  const [subject, setSubject] = useState(app.email_subject);
  const [body, setBody] = useState("");
  const [attach, setAttach] = useState({ cv: true, letter: true });
  const [confirmOpen, setConfirmOpen] = useState(false);
  const send = useMutation({
    mutationFn: () => api<Application>(`/applications/${app.id}/send`, {
      method: "POST", json: { to, subject, body: body || defaultBody, attach_cv: attach.cv, attach_letter: attach.letter },
    }),
    onSuccess: (a) => { actions.onDone(a); setConfirmOpen(false); toast.success(`Candidature envoyée à ${a.sent_to}`); },
    onError: (e) => { setConfirmOpen(false); toast.error(e.message); },
  });

  return (
    <div className="space-y-10">
      {app.sent_at && (
        <p className="rounded-lg border border-strong/30 bg-strong/5 px-4 py-3 text-sm">
          Envoyée le {formatDate(app.sent_at)}{app.sent_to && ` à ${app.sent_to}`}.
          {app.follow_up_at && ` Pense à relancer à partir du ${formatDate(app.follow_up_at)} si tu n'as pas de réponse.`}
        </p>
      )}

      <section>
        <h2 className="text-lg font-semibold">Par e-mail</h2>
        {!mail?.configured ? (
          <div className="mt-3 rounded-lg border border-dashed p-4 text-sm">
            <p className="font-medium">L'envoi d'e-mails n'est pas encore configuré.</p>
            <ol className="mt-2 list-decimal space-y-1 pl-5 text-muted-foreground">
              <li>Crée un mot de passe d'application Gmail sur myaccount.google.com/apppasswords (la validation en deux étapes doit être activée).</li>
              <li>Ajoute dans <code>backend/.env</code> : <code>SMTP_USER=ton.adresse@gmail.com</code> et <code>SMTP_PASSWORD=le mot de passe à 16 lettres</code>.</li>
              <li>Recharge cette page.</li>
            </ol>
          </div>
        ) : (
          <div className="mt-3 space-y-4">
            <p className="text-sm text-muted-foreground">Envoyé depuis {mail.from}. Rien ne part sans ta confirmation.</p>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="to">Destinataire</Label>
                <Input id="to" type="email" value={to} onChange={(e) => setTo(e.target.value)} placeholder="recrutement@entreprise.com" />
                {app.contact_email && to === app.contact_email && <p className="text-xs text-muted-foreground">Adresse trouvée dans l'offre.</p>}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="mail-subject">Objet</Label>
                <Input id="mail-subject" value={subject} onChange={(e) => setSubject(e.target.value)} />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="mail-body">Message</Label>
              <Textarea id="mail-body" rows={9} value={body || defaultBody} onChange={(e) => setBody(e.target.value)} />
            </div>
            <div className="flex flex-wrap gap-5 text-sm">
              <label className="flex items-center gap-2"><Checkbox checked={attach.cv} onCheckedChange={(v) => setAttach({ ...attach, cv: Boolean(v) })} />Joindre le CV (PDF)</label>
              <label className="flex items-center gap-2"><Checkbox checked={attach.letter} onCheckedChange={(v) => setAttach({ ...attach, letter: Boolean(v) })} />Joindre la lettre (PDF)</label>
            </div>
            <Button onClick={() => setConfirmOpen(true)} disabled={!to || !subject}><Send />Envoyer la candidature</Button>
          </div>
        )}
      </section>

      <section>
        <h2 className="text-lg font-semibold">Sur le site de l'offre</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Télécharge tes documents, ouvre l'offre, puis utilise l'extension Chrome JobMatch pour pré-remplir le
          formulaire. Tu cliques toi-même sur « Envoyer » sur le site.
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          {app.job.url && <Button asChild variant="outline"><a href={app.job.url} target="_blank" rel="noreferrer"><ExternalLink />Ouvrir l'offre</a></Button>}
          <Button variant="outline" onClick={() => actions.download("cv")}><Download />CV</Button>
          <Button variant="outline" onClick={() => actions.download("letter")}><Download />Lettre</Button>
          {!app.sent_at && (
            <Button variant="ghost" onClick={() => actions.patch.mutate({ status: "sent" }, { onSuccess: () => toast.success("Candidature marquée comme envoyée") })}>
              J'ai envoyé ma candidature
            </Button>
          )}
        </div>
      </section>

      <Dialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Envoyer la candidature ?</DialogTitle>
            <DialogDescription>
              L'e-mail « {subject} » partira à {to}
              {attach.cv || attach.letter ? ` avec ${[attach.cv && "ton CV", attach.letter && "ta lettre"].filter(Boolean).join(" et ")} en PDF` : ""}.
              Un e-mail envoyé ne peut pas être annulé.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setConfirmOpen(false)}>Annuler</Button>
            <Button onClick={() => send.mutate()} disabled={send.isPending}><Send />{send.isPending ? "Envoi…" : "Envoyer"}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default function ApplicationPage() {
  const id = Number(useParams().id);
  const { data: app, isLoading, error } = useApplication(id);
  const actions = useApplicationActions(id);
  const [notes, setNotes] = useState<string | null>(null);
  const navigate = useNavigate();
  const qc = useQueryClient();

  if (isLoading) return <div className="space-y-4"><Skeleton className="h-10 w-2/3" /><Skeleton className="h-96" /></div>;
  if (error || !app) return <p className="py-20 text-center">{error?.message ?? "Candidature introuvable"}</p>;

  const remove = () => {
    if (!confirm("Supprimer ce dossier de candidature ? Cette action est définitive.")) return;
    api(`/applications/${id}`, { method: "DELETE" }).then(() => {
      qc.invalidateQueries({ queryKey: keys.applications });
      navigate("/candidatures");
    });
  };

  return (
    <div>
      <Link to="/candidatures" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" /> Toutes les candidatures
      </Link>
      <div className="mt-6 grid gap-10 lg:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="min-w-0">
          <header>
            <h1 className="text-3xl font-semibold leading-tight">{app.job.title}</h1>
            <p className="mt-2 text-muted-foreground">{[app.job.company, app.job.location].filter(Boolean).join(", ")}</p>
            <Link to={`/offres/${app.job.id}`} className="mt-1 inline-block text-sm text-primary underline-offset-4 hover:underline">
              Voir l'analyse de l'offre et ton score
            </Link>
            {app.generated_by === "rules" && (
              <p className="mt-4 rounded-lg border border-saffron/60 bg-saffron/10 px-4 py-3 text-sm">
                Dossier généré en version simplifiée (IA indisponible). Clique sur « Regénérer » quand l'IA est active.
              </p>
            )}
          </header>
          <Tabs defaultValue="letter" className="mt-8">
            <TabsList>
              <TabsTrigger value="letter">Lettre</TabsTrigger>
              <TabsTrigger value="cv">CV adapté</TabsTrigger>
              <TabsTrigger value="answers">Réponses</TabsTrigger>
              <TabsTrigger value="send">Envoyer</TabsTrigger>
            </TabsList>
            <TabsContent value="letter" className="mt-6"><LetterTab app={app} actions={actions} /></TabsContent>
            <TabsContent value="cv" className="mt-6"><CvTab app={app} actions={actions} /></TabsContent>
            <TabsContent value="answers" className="mt-6"><AnswersTab app={app} actions={actions} /></TabsContent>
            <TabsContent value="send" className="mt-6"><SendTab app={app} actions={actions} /></TabsContent>
          </Tabs>
        </div>

        <aside className="space-y-6 lg:sticky lg:top-20 lg:self-start">
          <div className="space-y-1.5">
            <Label htmlFor="status">Statut</Label>
            <select id="status" value={app.status}
                    onChange={(e) => actions.patch.mutate({ status: e.target.value as AppStatus })}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
              {STATUS_ORDER.map((s) => <option key={s} value={s}>{STATUS_LABEL[s]}</option>)}
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="lang">Langue du dossier</Label>
            <select id="lang" value={app.language} disabled={actions.regenerate.isPending}
                    onChange={(e) => {
                      if (confirm("Regénérer le CV, la lettre et les réponses dans cette langue ?"))
                        actions.regenerate.mutate({ parts: ["cv", "letter", "answers"], language: e.target.value as "fr" | "en" });
                    }}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
              <option value="fr">Français</option>
              <option value="en">Anglais</option>
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="notes">Notes</Label>
            <Textarea id="notes" rows={6} value={notes ?? app.notes} placeholder="Contact, échanges, date d'entretien…"
                      onChange={(e) => setNotes(e.target.value)}
                      onBlur={() => notes !== null && notes !== app.notes && actions.patch.mutate({ notes })} />
          </div>
          <Button variant="ghost" className="text-muted-foreground" onClick={remove}><Trash2 />Supprimer le dossier</Button>
        </aside>
      </div>
    </div>
  );
}
