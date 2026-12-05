import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { Wordmark } from "@/components/app/Layout";
import { ScoreNumber, ScoreRuler } from "@/components/app/Score";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/hooks/useAuth";

const DEMO_CRITERIA = [
  { key: "required_skills", label: "Compétences exigées", score: 0.83, weight: 42, detail: "5/6 compétences exigées couvertes" },
  { key: "semantic", label: "Proximité globale du parcours", score: 0.74, weight: 21, detail: "" },
  { key: "nice_skills", label: "Compétences souhaitées", score: 0.5, weight: 10.5, detail: "" },
  { key: "experience", label: "Expérience", score: 1, weight: 10.5, detail: "" },
  { key: "location", label: "Localisation", score: 1, weight: 10.5, detail: "" },
  { key: "title", label: "Poste visé", score: 0.6, weight: 5.5, detail: "" },
];

export default function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  if (user) return <Navigate to="/" replace />;

  const onSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setError("");
    setPending(true);
    try {
      if (mode === "login") {
        await login(String(f.get("email")), String(f.get("password")));
        navigate((location.state as { from?: string })?.from ?? "/");
      } else {
        await register(String(f.get("email")), String(f.get("password")), String(f.get("full_name")));
        navigate("/profil/import-cv");
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setPending(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <aside className="hidden flex-col justify-between bg-foreground p-12 text-background lg:flex">
        <Wordmark />
        <div className="max-w-md">
          <h1 className="text-4xl font-semibold leading-[1.1]">
            Les offres qui te correspondent, et la raison de chaque score.
          </h1>
          <p className="mt-4 text-background/70">
            Importe ton CV une fois. Chaque offre est comparée à ton profil, critère par critère, avec les compétences
            qu'il te manque et où les apprendre.
          </p>
          <div className="mt-10 rounded-lg bg-background p-6 text-foreground">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="font-medium">Développeur Full Stack</p>
                <p className="text-sm text-muted-foreground">TechCorp, Casablanca</p>
              </div>
              <ScoreNumber score={82} band="strong" />
            </div>
            <div className="mt-5 [&_ul]:hidden">
              <ScoreRuler criteria={DEMO_CRITERIA} band="strong" />
            </div>
            <p className="mt-3 text-xs text-muted-foreground">Il te manque : Docker (souhaitable)</p>
          </div>
        </div>
        <p className="text-xs text-background/50">Tes données restent sur ton serveur.</p>
      </aside>

      <section className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden"><Wordmark /></div>
          <h2 className="text-2xl font-semibold">{mode === "login" ? "Connexion" : "Créer ton compte"}</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {mode === "login" ? "Content de te revoir." : "Il faut une minute, ensuite on importe ton CV."}
          </p>
          <form onSubmit={onSubmit} className="mt-8 space-y-4">
            {mode === "register" && (
              <div className="space-y-1.5">
                <Label htmlFor="full_name">Nom complet</Label>
                <Input id="full_name" name="full_name" autoComplete="name" required />
              </div>
            )}
            <div className="space-y-1.5">
              <Label htmlFor="email">E-mail</Label>
              <Input id="email" name="email" type="email" autoComplete="email" required />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="password">Mot de passe</Label>
              <Input id="password" name="password" type="password" minLength={8} required
                     autoComplete={mode === "login" ? "current-password" : "new-password"} />
              {mode === "register" && <p className="text-xs text-muted-foreground">8 caractères minimum.</p>}
            </div>
            {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
            <Button type="submit" className="w-full" disabled={pending}>
              {pending ? "Un instant…" : mode === "login" ? "Se connecter" : "Créer mon compte"}
            </Button>
          </form>
          <p className="mt-6 text-sm text-muted-foreground">
            {mode === "login" ? "Pas encore de compte ? " : "Déjà inscrit ? "}
            <button type="button" className="font-medium text-primary underline-offset-4 hover:underline"
                    onClick={() => navigate(mode === "login" ? "/inscription" : "/connexion")}>
              {mode === "login" ? "Créer un compte" : "Se connecter"}
            </button>
          </p>
        </div>
      </section>
    </div>
  );
}
