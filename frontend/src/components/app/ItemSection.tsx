import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";

import { api } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useProfileMutation } from "@/hooks/queries";

export interface Field {
  name: string;
  label: string;
  type?: "text" | "month" | "textarea" | "select" | "url";
  options?: { value: string; label: string }[];
  required?: boolean;
  placeholder?: string;
  half?: boolean;
}

type Item = { id: number; current?: boolean };

/** Liste éditable d'éléments du profil (expériences, formations, certificats). */
export function ItemSection<T extends Item>({
  title, endpoint, items, fields, render, hasCurrent, addLabel, emptyText,
}: {
  title: string; endpoint: string; items: T[]; fields: Field[]; render: (item: T) => ReactNode;
  hasCurrent?: boolean; addLabel: string; emptyText: string;
}) {
  const [editing, setEditing] = useState<Partial<T> | null>(null);
  const [current, setCurrent] = useState(false);

  const save = useProfileMutation((body: Record<string, unknown>) =>
    editing?.id
      ? api(`/profile/${endpoint}/${editing.id}`, { method: "PUT", json: body })
      : api(`/profile/${endpoint}`, { method: "POST", json: body }));
  const remove = useProfileMutation((id: number) => api(`/profile/${endpoint}/${id}`, { method: "DELETE" }));

  const open = (item: Partial<T>) => {
    save.reset();
    setCurrent(Boolean(item.current));
    setEditing(item);
  };

  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const data: Record<string, unknown> = Object.fromEntries(new FormData(e.currentTarget));
    if (hasCurrent) {
      data.current = current;
      if (current) data.end_date = "";
    }
    save.mutate(data, { onSuccess: () => setEditing(null) });
  };

  return (
    <section>
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold">{title}</h2>
        <Button variant="ghost" size="sm" onClick={() => open({} as Partial<T>)}><Plus />{addLabel}</Button>
      </div>
      {items.length === 0 ? (
        <p className="mt-3 text-sm text-muted-foreground">{emptyText}</p>
      ) : (
        <ul className="mt-3 divide-y rounded-lg border bg-card">
          {items.map((item) => (
            <li key={item.id} className="group flex gap-4 px-5 py-4">
              <div className="min-w-0 flex-1">{render(item)}</div>
              <div className="flex shrink-0 gap-1 opacity-60 group-hover:opacity-100 group-focus-within:opacity-100">
                <Button variant="ghost" size="icon" onClick={() => open(item)} aria-label="Modifier"><Pencil /></Button>
                <Button variant="ghost" size="icon" onClick={() => remove.mutate(item.id)} aria-label="Supprimer"><Trash2 /></Button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <Dialog open={editing !== null} onOpenChange={(o) => !o && setEditing(null)}>
        <DialogContent className="max-w-xl">
          <DialogHeader><DialogTitle>{editing?.id ? "Modifier" : addLabel}</DialogTitle></DialogHeader>
          {editing && (
            <form onSubmit={onSubmit} className="grid grid-cols-2 gap-4">
              {fields.map((f) => {
                const value = String((editing as Record<string, unknown>)[f.name] ?? "");
                const disabled = f.name === "end_date" && current;
                return (
                  <div key={f.name} className={f.half ? "space-y-1.5" : "col-span-2 space-y-1.5"}>
                    <Label htmlFor={`f-${f.name}`}>{f.label}</Label>
                    {f.type === "textarea" ? (
                      <Textarea id={`f-${f.name}`} name={f.name} defaultValue={value} rows={4} placeholder={f.placeholder} />
                    ) : f.type === "select" ? (
                      <select id={`f-${f.name}`} name={f.name} defaultValue={value}
                              className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-sm">
                        {f.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                      </select>
                    ) : (
                      <Input id={`f-${f.name}`} name={f.name} defaultValue={value} required={f.required}
                             type={f.type === "month" ? "month" : f.type === "url" ? "url" : "text"}
                             disabled={disabled} placeholder={f.placeholder} />
                    )}
                  </div>
                );
              })}
              {hasCurrent && (
                <label className="col-span-2 flex items-center gap-2 text-sm">
                  <Checkbox checked={current} onCheckedChange={(v) => setCurrent(Boolean(v))} />
                  En cours actuellement
                </label>
              )}
              {save.error && <p role="alert" className="col-span-2 text-sm text-destructive">{save.error.message}</p>}
              <DialogFooter className="col-span-2">
                <Button type="submit" disabled={save.isPending}>{save.isPending ? "Enregistrement…" : "Enregistrer"}</Button>
              </DialogFooter>
            </form>
          )}
        </DialogContent>
      </Dialog>
    </section>
  );
}
