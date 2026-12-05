import type { Band, Criterion } from "@/api/types";
import { BAND_BG, BAND_LABEL, BAND_TEXT } from "@/lib/labels";
import { cn } from "@/lib/utils";

/** Le score en grand : un nombre, pas une jauge décorative. */
export function ScoreNumber({ score, band, size = "md" }: { score: number; band: Band; size?: "md" | "xl" }) {
  return (
    <div className={cn("flex flex-col items-start leading-none", size === "xl" ? "gap-1.5" : "gap-1")}>
      <span
        className={cn("tabular font-semibold tracking-tight", BAND_TEXT[band], size === "xl" ? "text-6xl" : "text-3xl")}
        aria-label={`Score de correspondance ${score} sur 100`}
      >
        {score}
        <span className={cn("font-normal text-muted-foreground", size === "xl" ? "text-2xl" : "text-base")}>%</span>
      </span>
      {size === "xl" && <span className={cn("text-sm font-medium", BAND_TEXT[band])}>{BAND_LABEL[band]}</span>}
    </div>
  );
}

/**
 * La « règle de score » : chaque critère est un segment dont la largeur = son poids,
 * et le remplissage = ton niveau sur ce critère. La somme des parties remplies = le score.
 */
export function ScoreRuler({ criteria, band }: { criteria: Criterion[]; band: Band }) {
  return (
    <div>
      <div className="flex h-4 w-full gap-0.5 overflow-hidden rounded-sm" role="img"
           aria-label="Répartition du score par critère">
        {criteria.map((c) => (
          <div key={c.key} className="relative h-full bg-muted" style={{ width: `${c.weight}%` }} title={c.label}>
            <div className={cn("absolute inset-y-0 left-0", BAND_BG[band])}
                 style={{ width: `${Math.round(c.score * 100)}%` }} />
          </div>
        ))}
      </div>
      <ul className="mt-6 space-y-5">
        {criteria.map((c) => (
          <li key={c.key} className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1">
            <span className="text-sm font-medium">{c.label}</span>
            <span className="tabular text-sm text-muted-foreground">
              <span className="font-medium text-foreground">{Math.round(c.score * 100)}</span>/100
              <span className="ml-2 text-xs">poids {Math.round(c.weight)} %</span>
            </span>
            <div className="col-span-2 h-1.5 overflow-hidden rounded-full bg-muted">
              <div className="h-full rounded-full bg-primary/70" style={{ width: `${Math.round(c.score * 100)}%` }} />
            </div>
            {c.detail && <p className="col-span-2 text-sm text-muted-foreground">{c.detail}</p>}
          </li>
        ))}
      </ul>
    </div>
  );
}
