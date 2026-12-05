import { Plus, X } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { toast } from "sonner";

import { api } from "@/api/client";
import type { Level, Skill, SkillCategory } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useProfileMutation, useSkillSuggestions } from "@/hooks/queries";
import { CATEGORY_LABEL, LEVEL_LABEL } from "@/lib/labels";
import { cn } from "@/lib/utils";

const LEVELS = Object.keys(LEVEL_LABEL) as Level[];
const CATEGORY_ORDER: SkillCategory[] = ["technical", "language", "managerial", "soft", "other"];

function SkillInput({ onAdd, pending }: { onAdd: (name: string, level: Level) => void; pending: boolean }) {
  const [name, setName] = useState("");
  const [level, setLevel] = useState<Level>("intermediate");
  const [options, setOptions] = useState<{ name: string }[]>([]);
  const [active, setActive] = useState(-1);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!name.trim()) return setOptions([]);
    const t = setTimeout(() => {
      api<{ name: string }[]>(`/profile/skills/search?q=${encodeURIComponent(name.trim())}`)
        .then(setOptions).catch(() => setOptions([]));
    }, 150);
    return () => clearTimeout(t);
  }, [name]);

  const submit = (value: string) => {
    if (!value.trim()) return;
    onAdd(value.trim(), level);
    setName("");
    setOptions([]);
    setActive(-1);
  };

  return (
    <form className="flex flex-wrap gap-2" onSubmit={(e: FormEvent) => { e.preventDefault(); submit(active >= 0 ? options[active].name : name); }}>
      <div ref={box} className="relative min-w-56 flex-1">
        <Input value={name} onChange={(e) => { setName(e.target.value); setActive(-1); }}
               placeholder="Ajouter une compétence (ex. Python, Gestion de projet, Anglais)"
               aria-label="Nouvelle compétence" aria-autocomplete="list" role="combobox"
               aria-expanded={options.length > 0}
               onKeyDown={(e) => {
                 if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, options.length - 1)); }
                 if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, -1)); }
                 if (e.key === "Escape") setOptions([]);
               }} />
        {options.length > 0 && (
          <ul role="listbox" className="absolute z-20 mt-1 w-full overflow-hidden rounded-md border bg-popover py-1 shadow-md">
            {options.map((o, i) => (
              <li key={o.name} role="option" aria-selected={i === active}
                  onMouseDown={(e) => { e.preventDefault(); submit(o.name); }}
                  className={cn("cursor-pointer px-3 py-1.5 text-sm", i === active ? "bg-accent" : "hover:bg-muted")}>
                {o.name}
              </li>
            ))}
          </ul>
        )}
      </div>
      <select value={level} onChange={(e) => setLevel(e.target.value as Level)} aria-label="Niveau"
              className="h-10 rounded-md border border-input bg-background px-3 text-sm">
        {LEVELS.map((l) => <option key={l} value={l}>{LEVEL_LABEL[l]}</option>)}
      </select>
      <Button type="submit" variant="outline" disabled={pending || !name.trim()}><Plus />Ajouter</Button>
    </form>
  );
}

export function SkillsSection({ skills }: { skills: Skill[] }) {
  const { data: suggestions } = useSkillSuggestions();
  const add = useProfileMutation((v: { name: string; level: Level }) =>
    api("/profile/skills", { method: "POST", json: v }));
  const update = useProfileMutation((v: { id: number; level: Level }) =>
    api(`/profile/skills/${v.id}`, { method: "PATCH", json: { level: v.level } }));
  const remove = useProfileMutation((id: number) => api(`/profile/skills/${id}`, { method: "DELETE" }));

  const addSkill = (name: string, level: Level) =>
    add.mutate({ name, level }, { onError: (e) => toast.error(e.message) });

  const groups = CATEGORY_ORDER.map((c) => ({ c, items: skills.filter((s) => s.category === c) })).filter((g) => g.items.length);

  return (
    <section>
      <div className="flex items-baseline justify-between">
        <h2 className="text-xl font-semibold">Compétences</h2>
        <span className="tabular text-sm text-muted-foreground">{skills.length} / 100</span>
      </div>
      <p className="mt-1 text-sm text-muted-foreground">
        Ton niveau compte dans le score : une compétence « Débutant » couvre une exigence à 60 %, « Avancé » à 100 %.
      </p>
      <div className="mt-4"><SkillInput onAdd={addSkill} pending={add.isPending} /></div>

      <div className="mt-6 space-y-5">
        {groups.map(({ c, items }) => (
          <div key={c}>
            <h3 className="text-sm font-medium text-muted-foreground">{CATEGORY_LABEL[c]}</h3>
            <ul className="mt-2 flex flex-wrap gap-2">
              {items.map((s) => (
                <li key={s.id} className="inline-flex items-center gap-1 rounded-md border bg-card py-1 pl-2.5 pr-1 text-sm">
                  <span className="font-medium">{s.name}</span>
                  <select value={s.level} aria-label={`Niveau en ${s.name}`}
                          onChange={(e) => update.mutate({ id: s.id, level: e.target.value as Level })}
                          className="rounded bg-transparent px-1 text-xs text-muted-foreground hover:bg-muted">
                    {LEVELS.map((l) => <option key={l} value={l}>{LEVEL_LABEL[l]}</option>)}
                  </select>
                  <button type="button" onClick={() => remove.mutate(s.id)} aria-label={`Retirer ${s.name}`}
                          className="rounded p-0.5 text-muted-foreground hover:bg-muted hover:text-foreground">
                    <X className="size-3.5" />
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      {suggestions && suggestions.length > 0 && (
        <div className="mt-6 rounded-lg border border-dashed p-4">
          <h3 className="text-sm font-medium">Compétences que tu as probablement</h3>
          <p className="text-sm text-muted-foreground">Déduites de ton parcours. Ajoute seulement celles que tu maîtrises.</p>
          <ul className="mt-3 flex flex-wrap gap-2">
            {suggestions.slice(0, 15).map((s) => (
              <li key={s.name}>
                <button type="button" title={s.reason} onClick={() => addSkill(s.name, "intermediate")}
                        className="inline-flex items-center gap-1 rounded-md border bg-background px-2.5 py-1 text-sm hover:border-primary hover:text-primary">
                  <Plus className="size-3.5" />{s.name}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
