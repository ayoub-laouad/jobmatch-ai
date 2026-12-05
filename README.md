# JobMatch AI

Plateforme web de recherche d'emploi intelligente : un profil unique (rempli automatiquement depuis ton CV), des offres agrégées depuis des sources légales, un **score de correspondance expliqué critère par critère**, un **dossier de candidature généré pour chaque offre** (CV adapté, lettre, réponses, envoi par e-mail ou pré-remplissage du formulaire) et une **simulation d'entretien** notée, à l'écrit ou à l'oral.

Réalisation du cahier des charges *Application de Recherche d'Emploi Intelligente* (INSEA, M2SI).

---

## Aperçu

Captures réalisées avec une candidate fictive et des offres de démonstration.

| Offres classées par score | Score expliqué critère par critère |
|---|---|
| ![Liste des offres](docs/captures/1-offres.png) | ![Détail du score](docs/captures/2-score.png) |
| **Import de CV avec révision** | **Dossier de candidature généré** |
| ![Import de CV](docs/captures/3-import-cv.png) | ![Dossier de candidature](docs/captures/4-dossier.png) |
| **CV adapté en PDF** | **Entretien oral** |
| ![CV PDF](docs/captures/5-cv-pdf.png) | ![Entretien oral](docs/captures/6-entretien-oral.png) |
| **Bilan d'entretien** | **Extension Chrome** |
| ![Bilan](docs/captures/7-bilan.png) | ![Extension Chrome](docs/captures/8-extension.png) |

---

## Démarrage rapide (Windows)

Prérequis : **Python 3.10+** (Anaconda convient) et **Node.js 20.19+** ([nodejs.org](https://nodejs.org)).

1. Double-clique sur **`installer.bat`** (une seule fois, quelques minutes).
   Si Python n'est pas trouvé, lance-le depuis l'*Anaconda Prompt* : `cd` vers ce dossier puis `installer.bat`.
2. Configure l'IA gratuite (voir ci-dessous) dans `backend\.env`.
3. Double-clique sur **`demarrer.bat`** : l'API et l'interface s'ouvrent, puis le navigateur sur http://localhost:5173.
4. Facultatif : configure l'envoi d'e-mails (section `SMTP` de `backend\.env`) et installe l'extension Chrome (`extension\README.md`).

Après une mise à jour du projet, relance **`installer.bat`** pour installer les nouvelles dépendances.

Pour avoir des offres tout de suite sans internet : `python -m app.cli seed-demo` dans `backend` (environnement activé) ajoute 8 offres fictives.

### Lancement manuel (tout système)

```bash
# Backend
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/macOS : source .venv/bin/activate)
pip install -r requirements-dev.txt
copy .env.example .env          # Linux/macOS : cp
python -m uvicorn app.main:app --reload --port 8000

# Frontend (autre terminal)
cd frontend
npm install
npm run dev
```

Documentation interactive de l'API : http://localhost:8000/docs

---

## IA gratuite : configuration

L'application fonctionne **sans IA** (mode simplifié : analyse par règles et référentiel de compétences). L'IA rend l'import de CV complet (expériences, formations) et l'analyse des offres plus fine.

| Option | Coût | Qualité | Confidentialité | Configuration dans `backend/.env` |
|---|---|---|---|---|
| **Groq** (recommandé) | Gratuit, sans carte bancaire | Très bonne (modèle choisi automatiquement, ex. GPT-OSS 120B), très rapide | Données envoyées à Groq, non utilisées pour l'entraînement | `LLM_PROVIDER=groq` et `LLM_API_KEY=gsk_...` (clé sur [console.groq.com/keys](https://console.groq.com/keys)) |
| **Ollama** (local) | Gratuit | Bonne (dépend de ton PC) | Rien ne quitte ton PC | `ollama pull qwen2.5:7b` puis `LLM_PROVIDER=ollama` |
| Autre service compatible OpenAI | Variable | Variable | Variable | `LLM_PROVIDER=openai_compatible`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` |

Le **matching sémantique** tourne en local et gratuitement avec un modèle multilingue (FR/EN/AR) téléchargé une seule fois (~220 Mo) au premier démarrage. Sans lui, un repli lexical prend le relais automatiquement. L'indicateur en haut à droite de l'interface montre l'état de l'IA et du matching.

---

## Fonctionnalités

| Exigence du CDCF | Statut | Détails |
|---|---|---|
| 4.1.1 Informations personnelles | ✅ | Validation e-mail / téléphone en temps réel côté API |
| 4.1.2 Compétences | ✅ | Autocomplétion sur un référentiel de 200 compétences (FR/EN, synonymes), 4 niveaux, catégories, limite de 100 |
| 4.1.3 Certificats | ✅ | Sans upload de justificatif pour l'instant |
| 4.1.4 Parcours académique | ✅ | Cohérence chronologique vérifiée, formations en cours |
| 4.1.5 Import et analyse de CV | ✅ | PDF, DOCX, ODT, 10 Mo max, **révision obligatoire** avant enregistrement |
| 4.1.6 Compétences implicites | ✅ | Suggestions déduites (Django ⇒ Python) et repérées dans le parcours |
| 4.2 Collecte d'offres | ✅ | API publiques Arbeitnow, Remotive, Adzuna (clé gratuite) + **import manuel d'une offre collée depuis n'importe quel site** ; dédoublonnage, limitation de débit |
| 4.3.1 Score de correspondance | ✅ | Vert > 70 %, orange 40-70 %, rouge < 40 %, **calcul transparent** critère par critère |
| 4.3.2 Compétences manquantes | ✅ | Classées critique / important / souhaitable, liens vers des ressources de formation |
| 4.4.1 Analyse approfondie de l'offre | ✅ | Règles + IA : compétences exigées/souhaitées, expérience, diplôme, missions |
| 4.4.2 CV et lettre adaptés | ✅ | CV réordonné et reformulé pour l'offre, lettre, réponses aux questions fréquentes ; PDF (Carlito, compatible ATS) ; FR/EN ; **l'IA ne peut ni inventer une compétence ni ajouter une expérience** (filtrées côté serveur) |
| 4.4.3 Candidature et remplissage de formulaires | ✅ | Envoi par e-mail (Gmail/SMTP) avec CV et lettre en PDF, après confirmation ; **extension Chrome** qui pré-remplit le formulaire du site et joint le CV, l'utilisateur envoie lui-même |
| Suivi des candidatures | ✅ | Statuts (prête, envoyée, entretien, offre, refus), notes, rappel de relance 7 jours après l'envoi |
| 4.5 Simulation d'entretien | ✅ | **Entretien 100 % oral** : le recruteur (RH, technique ou les deux) pose les questions à voix haute, tu réponds au micro, il réagit et relance si la réponse est vague ; fin de réponse détectée au silence. Mode écrit aussi disponible. Note sur 10 par réponse, points forts, axes de progrès, réponse améliorée ; bilan final sur 100, lisible à voix haute, et historique. Voix et reconnaissance vocale du navigateur (Chrome ou Edge), gratuites |

Sans IA disponible, chaque fonction bascule sur une version simplifiée par règles et l'interface l'indique.

### Pourquoi pas de postulation 100 % automatique ?

LinkedIn, Indeed et la plupart des sites d'emploi interdisent les robots dans leurs conditions d'utilisation et les bloquent (CAPTCHA, bannissement du compte). JobMatch automatise donc tout ce qui peut l'être légalement : le dossier est généré, l'e-mail part en un clic, le formulaire du site se remplit seul. La validation finale reste à l'utilisateur, comme le prévoit le CDCF (4.4.3).

### Comment le score est calculé

Moyenne pondérée de critères indépendants ; un critère que l'offre ne précise pas est retiré et les poids sont renormalisés.

| Critère | Poids de base | Mesure |
|---|---|---|
| Compétences exigées | 40 | Couverture, pondérée par ton niveau (débutant 60 %, intermédiaire 85 %, avancé/expert 100 %, déduite 75 %) |
| Proximité globale du parcours | 20 | Similarité sémantique (embeddings) entre ton profil complet et l'offre |
| Compétences souhaitées | 10 | Couverture des « un plus » |
| Expérience | 10 | Années d'expérience (périodes qui se chevauchent fusionnées) / minimum demandé |
| Localisation | 10 | Ville, pays, télétravail selon tes préférences |
| Formation | 5 | Niveau d'études (bac+2 … doctorat) |
| Poste visé | 5 | Proximité de l'intitulé avec les postes que tu vises |

Code : `backend/app/modules/matching/engine.py`.

---

## Architecture

**Monolithe modulaire** : un seul backend FastAPI, découpé en modules qui correspondent un pour un aux microservices du rapport d'architecture. On garde la séparation des responsabilités sans le coût opérationnel de 6 services (Kubernetes, bus d'événements…) au stade MVP. Chaque module peut être extrait en service indépendant le jour où la charge le justifie.

```
Navigateur ── React (Vite, TypeScript, Tailwind, shadcn/ui)
                    │  /api (JSON, JWT)
                    ▼
            FastAPI  ─────────────────────────────────────────
            │ auth       → Auth Service                       │
            │ profile    → Profile Service                    │
            │ cv         → CV Parsing Service                 │
            │ applications → Application Service (+ PDF, SMTP)│
            │ interviews → Interview Simulation Service       │
            │ jobs       → Job Scraping Service               │
            │ matching   → Matching & Recommendation Service  │
            │ ai         → client LLM unique (Groq / Ollama…) │
            ──────────────────────────────────────────────────
                    │ SQLAlchemy + Alembic
                    ▼
            SQLite (dev)  /  PostgreSQL (prod : changer DATABASE_URL)
```

Écarts assumés par rapport aux documents de conception :
- **Web plutôt que React Native** : l'usage visé est sur PC. L'API REST pourra servir une application mobile plus tard sans modification.
- **API LinkedIn / Indeed / Glassdoor** : elles ne sont pas ouvertes au public pour ce type d'usage. On s'appuie sur des API publiques documentées, et sur l'import manuel d'offres, qui marche avec n'importe quel site sans enfreindre ses conditions d'utilisation.

```
backend/
  app/
    core/            config, base de données, sécurité (Argon2 + JWT), migrations
    modules/         auth, profile, cv, jobs (+ sources/), matching, ai, applications, interviews
    data/            référentiel de compétences (build_skills.py -> skills.json)
    cli.py           sync-jobs, seed-demo
  migrations/        Alembic
  tests/             pytest (52 tests)
frontend/
  src/
    api/             client HTTP + types
    components/app/  règle de score, dialogues, sections du profil
    pages/           connexion, offres, détail d'offre, candidatures, entretiens, profil, import de CV
extension/           extension Chrome (Manifest V3) de pré-remplissage des formulaires
docs/captures/       captures d'écran du README
```

---

## Commandes utiles

```bash
cd backend
python -m pytest                              # tests
ruff check app tests                          # qualité du code
python -m app.cli sync-jobs --query "data"    # récupérer des offres (planifiable chaque jour)
python -m app.cli seed-demo                   # offres fictives de démonstration
alembic revision --autogenerate -m "..."      # après une modification des modèles
python -m app.data.build_skills               # régénérer le référentiel de compétences

cd frontend
npm run build                                 # build de production + vérification TypeScript
```

---

## Feuille de route

- **Sources** : sites d'emploi marocains et africains (après vérification de leurs conditions d'utilisation), synchronisation planifiée chaque jour, alertes par e-mail.
- **Candidature** : plusieurs modèles de CV, suivi automatique des réponses reçues par e-mail.
- **Production** : PostgreSQL + pgvector, Docker Compose, déploiement, RGPD (export et suppression du compte), référentiel ESCO, publication de l'extension sur le Chrome Web Store.

---

## Licence

Code sous licence [MIT](LICENSE). La police Carlito (`backend/app/data/fonts`) est distribuée sous licence SIL Open Font License 1.1 (`OFL-Carlito.txt`).
