"""Simulation d'entretien : questions adaptées au poste, évaluation de chaque réponse, bilan (CDCF 4.5)."""
from __future__ import annotations

import re
import uuid

from app.modules.ai import llm, prompts
from app.modules.applications.service import job_for_prompt, profile_for_prompt
from app.modules.jobs.models import Job
from app.modules.matching.skills import normalize
from app.modules.profile.service import FullProfile

TYPES = ("technical", "behavioral", "situational", "motivation")


def _lang_name(lang: str) -> str:
    return "français" if lang == "fr" else "anglais"


def _context(fp: FullProfile, job: Job | None, role: str, company: str) -> str:
    target = job_for_prompt(job) if job else f"Poste : {role}\nEntreprise : {company or 'non précisée'}"
    return f"POSTE VISÉ\n{target}\n\nPROFIL DU CANDIDAT\n{profile_for_prompt(fp)}"


# --- Questions ------------------------------------------------------------------
def questions_rules(fp: FullProfile, job: Job | None, role: str, count: int, lang: str,
                    interviewer: str = "mixed") -> list[dict]:
    """Banque de questions sans IA, formulées pour l'oral (vouvoiement), ordonnées selon le type d'entretien."""
    skills = (job.required_skills if job else []) or [s.name for s in fp.skills if s.category == "technical"]
    company = (job.company if job else "") or ("notre entreprise" if lang == "fr" else "our company")
    fr = lang == "fr"
    tech = [("technical",
             f"Comment avez-vous utilisé {sk} dans un projet récent, et quelles difficultés avez-vous rencontrées ?"
             if fr else f"How did you use {sk} in a recent project, and what challenges did you face?",
             ["contexte du projet", "ce que vous avez fait concrètement", "difficulté et solution", "résultat"]
             if fr else ["project context", "what you did", "challenge and solution", "result"]) for sk in skills[:4]]
    motivation = [
        ("motivation", f"Pour commencer, pourquoi ce poste de {role} chez {company} vous intéresse-t-il ?" if fr
         else f"To start, why are you interested in this {role} role at {company}?",
         ["connaissance de l'entreprise", "lien avec le parcours", "projet professionnel"] if fr
         else ["knowledge of the company", "link with your background", "career goals"]),
        ("motivation", "Où vous voyez-vous dans trois ans ?" if fr else "Where do you see yourself in three years?",
         ["objectif réaliste", "lien avec le poste", "envie de progresser"] if fr
         else ["realistic goal", "link with the role", "growth mindset"]),
    ]
    behavioral = [
        ("behavioral", "Racontez-moi une situation où vous avez dû résoudre un problème difficile en équipe." if fr
         else "Tell me about a time you solved a difficult problem in a team.",
         ["situation", "tâche", "action personnelle", "résultat chiffré si possible"] if fr
         else ["situation", "task", "your action", "measurable result"]),
        ("behavioral", "Parlez-moi d'un échec et de ce que vous en avez appris." if fr
         else "Tell me about a failure and what you learned from it.",
         ["situation honnête", "part de responsabilité", "ce qui a changé ensuite"] if fr
         else ["honest situation", "your responsibility", "what you changed afterwards"]),
    ]
    situational = [
        ("situational", "Vous découvrez une erreur importante juste avant une livraison. Que faites-vous ?" if fr
         else "You find a major bug right before a release. What do you do?",
         ["évaluer l'impact", "prévenir les bonnes personnes", "proposer une solution", "tirer des leçons"] if fr
         else ["assess impact", "inform the right people", "propose a fix", "lessons learned"]),
    ]
    if interviewer == "hr":
        order = [motivation[0], behavioral[0], situational[0], behavioral[1], motivation[1], *tech[:1]]
    elif interviewer == "tech":
        order = [*tech[:3], situational[0], behavioral[0], *tech[3:], motivation[0]]
    else:
        order = [motivation[0], *tech[:1], behavioral[0], *tech[1:2], situational[0], *tech[2:3], behavioral[1],
                 motivation[1]]
    pool = order + [q for q in tech + motivation + behavioral + situational if q not in order]
    return [{"type": t, "question": q, "expected_points": pts} for t, q, pts in pool[:count]]


def questions_llm(fp: FullProfile, job: Job | None, role: str, company: str, count: int, lang: str,
                  interviewer: str = "mixed") -> list[dict]:
    data = llm.chat_json(prompts.INTERVIEW_QUESTIONS_SYSTEM,
                         f"Langue : {_lang_name(lang)}\nType d'entretien : {interviewer}\nNombre de questions : {count}"
                         f"\n\n{_context(fp, job, role, company)}", max_tokens=2000)
    out = []
    for q in data.get("questions") or []:
        if isinstance(q, dict) and str(q.get("question", "")).strip():
            out.append({"type": q.get("type") if q.get("type") in TYPES else "behavioral",
                        "question": str(q["question"]).strip()[:600],
                        "expected_points": [str(p)[:200] for p in (q.get("expected_points") or [])][:6]})
    if len(out) < max(2, count // 2):
        raise llm.LLMUnavailable("trop peu de questions générées")
    return out[:count]


def new_question(q: dict, follow_up: bool = False) -> dict:
    return {**q, "id": uuid.uuid4().hex[:8], "answer": "", "score": None, "feedback": "", "strengths": [],
            "improvements": [], "improved_answer": "", "reaction": "", "follow_up": follow_up}


def build_questions(fp, job, role, company, count, lang, interviewer="mixed") -> tuple[list[dict], str, str]:
    by, warning = "rules", ""
    if llm.llm_configured():
        try:
            qs, by = questions_llm(fp, job, role, company, count, lang, interviewer), "llm"
        except llm.LLMUnavailable as e:
            warning = f"L'IA n'a pas répondu ({e}) : questions génériques utilisées."
            qs = questions_rules(fp, job, role, count, lang, interviewer)
    else:
        qs = questions_rules(fp, job, role, count, lang, interviewer)
    return [new_question(q) for q in qs], by, warning


# --- Évaluation -------------------------------------------------------------------
def evaluate_rules(question: dict, answer: str, lang: str) -> dict:
    """Évaluation simple sans IA : longueur, structure, couverture des points attendus."""
    words = len(answer.split())
    norm = normalize(answer)
    covered = [p for p in question.get("expected_points", [])
               if any(w in norm for w in normalize(p).split() if len(w) > 4)]
    has_example = bool(re.search(r"\d|par exemple|for example|projet|project|stage|internship", norm))
    n_points = len(question.get("expected_points", []))
    score = (1                                                       # a répondu
             + min(3, words // 30)                                   # développement (0-3)
             + (round(4 * len(covered) / n_points) if n_points else 2)  # points attendus couverts (0-4)
             + (2 if has_example else 0))                            # exemple concret
    score = 0 if words < 3 else (min(score, 2) if words < 12 else min(score, 10))
    fr = lang == "fr"
    missing = [p for p in question.get("expected_points", []) if p not in covered]
    reactions = (["D'accord, merci.", "Très bien, je vois.", "Merci pour cette réponse.", "Entendu."] if fr
                 else ["Okay, thank you.", "I see, thanks.", "Thank you for that.", "Understood."])
    follow_up = ""
    if 3 <= words < 40 and not has_example:
        follow_up = ("Pouvez-vous me donner un exemple concret, tiré de votre expérience ?" if fr
                     else "Could you give me a concrete example from your experience?")
    return {
        "reaction": reactions[words % len(reactions)],
        "follow_up": follow_up,
        "score": int(score),
        "feedback": ("Réponse évaluée sans IA (estimation). " if fr else "Evaluated without AI (estimate). ")
        + (("Développe davantage avec un exemple concret." if fr else "Expand with a concrete example.")
           if words < 40 else ("Bonne longueur ; vérifie que tu couvres tous les points." if fr
                               else "Good length; check you cover every point.")),
        "strengths": (["Exemple concret"] if fr else ["Concrete example"]) if has_example else [],
        "improvements": missing[:3],
        "improved_answer": "",
    }


def evaluate_llm(fp: FullProfile, job: Job | None, role: str, company: str, question: dict, answer: str,
                 lang: str) -> dict:
    data = llm.chat_json(prompts.INTERVIEW_EVAL_SYSTEM,
                         f"Langue : {_lang_name(lang)}\n\nQUESTION ({question['type']}) : {question['question']}\n"
                         f"Points attendus : {'; '.join(question.get('expected_points', []))}\n\n"
                         f"RÉPONSE DU CANDIDAT :\n{answer[:4000]}\n\n{_context(fp, job, role, company)}",
                         max_tokens=1500)
    try:
        score = max(0, min(10, int(round(float(data.get("score", 0))))))
    except (TypeError, ValueError):
        score = 0
    return {"score": score, "feedback": str(data.get("feedback", ""))[:1000],
            "reaction": str(data.get("reaction", "")).strip()[:300],
            "follow_up": str(data.get("follow_up", "")).strip()[:400],
            "strengths": [str(x)[:200] for x in (data.get("strengths") or [])][:4],
            "improvements": [str(x)[:200] for x in (data.get("improvements") or [])][:4],
            "improved_answer": str(data.get("improved_answer", ""))[:3000]}


def evaluate(fp, job, role, company, question, answer, lang) -> tuple[dict, str]:
    if llm.llm_configured():
        try:
            return evaluate_llm(fp, job, role, company, question, answer, lang), ""
        except llm.LLMUnavailable as e:
            return evaluate_rules(question, answer, lang), f"L'IA n'a pas répondu ({e}) : évaluation approximative."
    return evaluate_rules(question, answer, lang), ""


# --- Bilan ------------------------------------------------------------------------
def summarize(questions: list[dict], lang: str) -> tuple[float, dict]:
    answered = [q for q in questions if q.get("score") is not None]
    overall = round(10 * sum(q["score"] for q in answered) / len(answered), 1) if answered else 0.0
    rules = {
        "verdict": (f"Score moyen : {overall:g}/100 sur {len(answered)} question(s)." if lang == "fr"
                    else f"Average score: {overall:g}/100 over {len(answered)} question(s)."),
        "strengths": [s for q in answered for s in q.get("strengths", [])][:3],
        "improvements": [s for q in answered for s in q.get("improvements", [])][:3],
        "next_steps": [],
    }
    if not answered or not llm.llm_configured():
        return overall, rules
    transcript = "\n\n".join(f"Q ({q['type']}) : {q['question']}\nR : {q.get('answer', '')[:1200]}\n"
                             f"Note : {q['score']}/10 ; retour : {q.get('feedback', '')}" for q in answered)
    try:
        data = llm.chat_json(prompts.INTERVIEW_SUMMARY_SYSTEM, f"Langue : {_lang_name(lang)}\n\n{transcript}",
                             max_tokens=1000)
    except llm.LLMUnavailable:
        return overall, rules
    return overall, {k: (str(data.get(k, ""))[:600] if k == "verdict" else
                         [str(x)[:250] for x in (data.get(k) or [])][:4])
                     for k in ("verdict", "strengths", "improvements", "next_steps")}


# --- Conversation orale : un tour de parole ----------------------------------------
INTENTS = ("answer", "clarify", "repeat", "wait", "candidate_question", "dont_know", "unclear")
MAX_CANDIDATE_TURNS = 5  # au-delà, on passe à la question suivante pour ne pas tourner en rond

_RX = {
    "clarify": re.compile(r"(comprend[s]? pas|pas (bien |tres bien )?compris|pas saisi|reformul|c est a dire|"
                          r"que voulez vous dire|qu entendez vous|(pouvez|pourriez) vous (m )?expliquer|"
                          r"expliquer la question|la passion|don t understand|what do you mean|rephrase|clarify)"),
    "repeat": re.compile(r"(repet|redire|redites|repeat|say that again|pas entendu)"),
    "wait": re.compile(r"(laissez moi reflechir|je reflechis|un instant|une seconde|un moment|let me think|"
                       r"give me a (second|moment))"),
    "dont_know": re.compile(r"(je (ne )?sais pas|aucune idee|je seche|pas d idee|i don t know|no idea|"
                            r"je ne vois pas|je n en sais rien)"),
    "candidate_question": re.compile(r"(^est ce que (vous|l entreprise|l equipe|le poste)|\bquel(le)? est (le|la) "
                                     r"(salaire|equipe|taille)|\bcombien\b|\bteletravail\b.*\?|^do you|^is there|"
                                     r"^what is the (salary|team))"),
}


def detect_intent_rules(text: str) -> str:
    n = normalize(text)
    words = len(n.split())
    if words < 2:
        return "unclear"
    if words <= 25:
        for intent in ("clarify", "repeat", "wait", "dont_know", "candidate_question"):
            if _RX[intent].search(n):
                return intent
        if text.strip().endswith("?") and words <= 15:
            return "candidate_question"
    return "answer"


def _candidate_text(question: dict, utterance: str) -> str:
    """Tout ce que le candidat a dit en réponse (hors demandes de reformulation, répétition, temps)."""
    said = [t["text"] for t in question.get("turns", [])
            if t["who"] == "candidate" and t.get("intent") in ("answer", "dont_know")]
    return " ".join([*said, utterance]).strip()


def turn_rules(question: dict, utterance: str, lang: str) -> dict:
    fr = lang == "fr"
    intent = detect_intent_rules(utterance)
    hints = question.get("hints", 0)
    points = question.get("expected_points", [])[:3]
    q = question["question"]
    if intent == "clarify":
        guide = (f" Vous pouvez par exemple parler de : {', '.join(points)}." if fr
                 else f" You could talk about: {', '.join(points)}.") if points else ""
        say = (f"Je reformule. {q}{guide}" if fr else f"Let me rephrase. {q}{guide}")
    elif intent == "repeat":
        say = f"Je répète : {q}" if fr else f"Sure: {q}"
    elif intent == "wait":
        say = "Bien sûr, prenez votre temps." if fr else "Of course, take your time."
    elif intent == "candidate_question":
        say = ("Je n'ai pas cette information sous les yeux, nous pourrons en reparler à la fin. "
               f"Pour revenir à ma question : {q}" if fr else
               f"I don't have that information at hand, we can discuss it at the end. Back to my question: {q}")
    elif intent == "unclear":
        say = ("Excusez-moi, je n'ai pas bien saisi. Pouvez-vous reformuler ?" if fr
               else "Sorry, I didn't catch that. Could you say it again?")
    elif intent == "dont_know" and hints == 0:
        tip = f" Une piste : pensez à {', '.join(points[:2])}." if points and fr else (
            f" A hint: think about {', '.join(points[:2])}." if points else "")
        say = (f"Pas de souci.{tip} Voulez-vous essayer ?" if fr else f"No problem.{tip} Would you like to try?")
    else:
        say = ""
    final = intent == "answer" or (intent == "dont_know" and hints > 0)
    out = {"intent": intent, "say": say, "final": final}
    if final:
        ev = evaluate_rules(question, _candidate_text(question, utterance), lang)
        if intent == "dont_know":
            ev["follow_up"] = ""
            out["say"] = ("Ce n'est pas grave, passons à la suite." if fr else "That's fine, let's move on.")
        else:
            out["say"] = ev["reaction"]
        out.update(ev)
        out["reaction"] = out["say"]
    return out


def turn_llm(fp: FullProfile, job: Job | None, role: str, company: str, interviewer: str, question: dict,
             utterance: str, lang: str) -> dict:
    exchange = "\n".join(f"{'Recruteur' if t['who'] == 'interviewer' else 'Candidat'} : {t['text']}"
                         for t in question.get("turns", [])) or "(aucun échange pour l'instant)"
    data = llm.chat_json(
        prompts.INTERVIEW_TURN_SYSTEM,
        f"Langue : {_lang_name(lang)}\nType d'entretien : {interviewer}\n\n{_context(fp, job, role, company)}\n\n"
        f"QUESTION POSÉE ({question['type']}) : {question['question']}\n"
        f"Points attendus : {'; '.join(question.get('expected_points', []))}\n"
        f"Indices déjà donnés : {question.get('hints', 0)}\n\n"
        f"ÉCHANGE SUR CETTE QUESTION :\n{exchange}\n\nDERNIÈRE PAROLE DU CANDIDAT :\n{utterance[:4000]}",
        max_tokens=1800)
    intent = data.get("intent") if data.get("intent") in INTENTS else "answer"
    hints = question.get("hints", 0)
    final = intent == "answer" or (intent == "dont_know" and (hints > 0 or bool(data.get("final"))))
    out = {"intent": intent, "say": str(data.get("say", "")).strip()[:800], "final": final}
    if final:
        try:
            score = max(0, min(10, int(round(float(data.get("score", 0))))))
        except (TypeError, ValueError):
            score = 0
        out.update(score=score, feedback=str(data.get("feedback", ""))[:1000],
                   strengths=[str(x)[:200] for x in (data.get("strengths") or [])][:4],
                   improvements=[str(x)[:200] for x in (data.get("improvements") or [])][:4],
                   improved_answer=str(data.get("improved_answer", ""))[:3000],
                   follow_up="" if intent == "dont_know" else str(data.get("follow_up", "")).strip()[:400],
                   reaction=out["say"])
        if not out["feedback"]:  # évaluation manquante : on complète par les règles
            ev = evaluate_rules(question, _candidate_text(question, utterance), lang)
            out.update({k: v for k, v in ev.items() if k not in ("reaction", "follow_up")})
    if not out["say"]:
        out["say"] = turn_rules(question, utterance, lang)["say"]
    return out


def take_turn(fp, job, role, company, interviewer, question, utterance, lang) -> tuple[dict, str]:
    n_candidate = sum(1 for t in question.get("turns", []) if t["who"] == "candidate") + 1
    warning = ""
    result = None
    if llm.llm_configured():
        try:
            result = turn_llm(fp, job, role, company, interviewer, question, utterance, lang)
        except llm.LLMUnavailable as e:
            warning = f"L'IA n'a pas répondu ({e}) : conversation simplifiée."
    if result is None:
        result = turn_rules(question, utterance, lang)
    if not result["final"] and n_candidate >= MAX_CANDIDATE_TURNS:  # éviter de tourner en rond
        ev = evaluate_rules(question, _candidate_text(question, utterance), lang)
        result.update(ev, final=True, follow_up="",
                      say=(result["say"] + " " if result["say"] else "") +
                      ("Passons à la question suivante." if lang == "fr" else "Let's move to the next question."))
        result["reaction"] = result["say"]
    result.setdefault("reaction", result["say"] if result["final"] else "")
    return result, warning


def closing_turn(job: Job | None, role: str, company: str, utterance: str, lang: str) -> tuple[bool, str]:
    """Réponse aux questions du candidat en fin d'entretien. Renvoie (terminé, texte à dire)."""
    n = normalize(utterance)
    if len(n.split()) <= 6 and re.search(r"\b(non|pas de question|c est tout|rien|merci|no|that s all|nothing)\b", n):
        return True, ""
    looks_like_question = "?" in utterance or re.match(
        r"(est ce|comment|quel|quelle|quels|combien|pourquoi|quand|ou |qui |y a t il|"
        r"do |does |what|how|is |are |when|where|who|can )", n)
    if not looks_like_question and not llm.llm_configured():
        return True, ""  # simple remarque : on conclut
    if llm.llm_configured():
        try:
            data = llm.chat_json(prompts.INTERVIEW_CLOSING_SYSTEM,
                                 f"Langue : {_lang_name(lang)}\n\n"
                                 + (job_for_prompt(job) if job else f"Poste : {role}\nEntreprise : {company}")
                                 + f"\n\nQUESTION DU CANDIDAT :\n{utterance[:2000]}", max_tokens=600)
            return bool(data.get("done")), str(data.get("say", "")).strip()[:800]
        except llm.LLMUnavailable:
            pass
    return False, ("Bonne question. Je n'ai pas tous les éléments ici, l'équipe vous répondra en détail."
                   if lang == "fr" else "Good question. I don't have all the details here; the team will follow up.")
