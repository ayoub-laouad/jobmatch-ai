import { LogOut } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useAuth } from "@/hooks/useAuth";
import { useHealth } from "@/hooks/queries";
import { cn } from "@/lib/utils";

export function Wordmark() {
  return (
    <span className="flex items-center gap-2 text-[17px] font-semibold tracking-tight">
      <svg viewBox="0 0 32 32" className="size-6" aria-hidden>
        <rect width="32" height="32" rx="7" className="fill-primary" />
        <rect x="6" y="19" width="20" height="5" rx="2.5" fill="#fff" opacity=".35" />
        <rect x="6" y="19" width="14" height="5" rx="2.5" fill="#fff" />
        <circle cx="20" cy="11" r="4" className="fill-saffron" />
      </svg>
      JobMatch
    </span>
  );
}

function AiStatus() {
  const { data, isError } = useHealth();
  const failing = Boolean(data?.llm.last_error);
  const ok = data?.llm.configured && !failing;
  const label = isError
    ? "Serveur injoignable"
    : failing ? `Dernier appel à l'IA en échec : ${data?.llm.last_error}`
    : ok ? `IA active (${data?.llm.model})` : "IA non configurée : mode simplifié";
  const semantic = data?.embeddings.mode === "semantic";
  return (
    <Tooltip>
      <TooltipTrigger className="flex items-center gap-2 rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-muted">
        <span className={cn("size-2 rounded-full", isError || failing ? "bg-weak" : ok ? "bg-strong" : "bg-medium")} />
        <span className="hidden sm:inline">{isError ? "Hors ligne" : failing ? "IA en erreur" : ok ? "IA active" : "IA inactive"}</span>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs text-xs leading-relaxed">
        <p>{label}</p>
        {data && (
          <p className="mt-1 text-muted-foreground">
            Matching {semantic ? "sémantique (modèle local)" : data.embeddings.mode === "loading"
              ? "sémantique en cours de chargement" : "lexical (modèle sémantique indisponible)"}
          </p>
        )}
      </TooltipContent>
    </Tooltip>
  );
}

const navClass = ({ isActive }: { isActive: boolean }) =>
  cn("whitespace-nowrap rounded-md px-2.5 py-1.5 text-sm transition-colors sm:px-3",
     isActive ? "bg-secondary font-medium text-secondary-foreground" : "text-muted-foreground hover:text-foreground");

export function Layout() {
  const { user, logout } = useAuth();
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-30 border-b bg-background/90 backdrop-blur">
        <div className="container flex h-14 items-center gap-3 sm:gap-6">
          <NavLink to="/" aria-label="Accueil" className="shrink-0 [&_span]:max-sm:text-[0px] [&_svg]:max-sm:text-base"><Wordmark /></NavLink>
          <nav className="-mx-1 flex items-center gap-1 overflow-x-auto px-1">
            <NavLink to="/" end className={navClass}>Offres</NavLink>
            <NavLink to="/candidatures" className={navClass}>Candidatures</NavLink>
            <NavLink to="/entretiens" className={navClass}>Entretiens</NavLink>
            <NavLink to="/profil" className={navClass}>Mon profil</NavLink>
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <AiStatus />
            <span className="hidden text-sm text-muted-foreground md:inline">{user?.full_name || user?.email}</span>
            <Button variant="ghost" size="icon" onClick={logout} aria-label="Se déconnecter">
              <LogOut />
            </Button>
          </div>
        </div>
      </header>
      <main className="container py-8">
        <Outlet />
      </main>
    </div>
  );
}
