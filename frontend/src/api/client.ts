const TOKEN_KEY = "jobmatch.token";

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

const FIELD_LABELS: Record<string, string> = {
  email: "E-mail", password: "Mot de passe", phone: "Téléphone", start_date: "Date de début",
  end_date: "Date de fin", text: "Texte de l'offre", title: "Intitulé", school: "Établissement", name: "Nom",
};

/** Transforme les erreurs FastAPI (texte ou liste de validations) en un message lisible. */
function readableError(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown })?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((d: { loc?: string[]; msg?: string }) => {
        const field = d.loc?.[d.loc.length - 1] ?? "";
        const msg = (d.msg ?? "").replace(/^Value error, /, "");
        return FIELD_LABELS[field] ? `${FIELD_LABELS[field]} : ${msg}` : msg;
      })
      .join(" ; ");
  }
  if (status === 0) return "Le serveur ne répond pas. Vérifie que le backend est lancé.";
  return `Erreur ${status}`;
}

export async function api<T>(path: string, options: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, headers, ...rest } = options;
  const token = tokenStore.get();
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      ...rest,
      headers: {
        ...(json !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...headers,
      },
      body: json !== undefined ? JSON.stringify(json) : rest.body,
    });
  } catch {
    throw new ApiError(0, readableError(null, 0));
  }
  if (res.status === 401 && token) {
    tokenStore.clear();
    window.location.assign("/connexion");
  }
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, readableError(body, res.status));
  return body as T;
}

/** Télécharge un fichier protégé (PDF) : l'en-tête d'authentification empêche un simple lien. */
export async function downloadFile(path: string, fallbackName: string) {
  const res = await fetch(`/api${path}`, { headers: { Authorization: `Bearer ${tokenStore.get() ?? ""}` } });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, readableError(body, res.status));
  }
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const name = /filename="([^"]+)"/.exec(disposition)?.[1] ?? fallbackName;
  const url = URL.createObjectURL(await res.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
