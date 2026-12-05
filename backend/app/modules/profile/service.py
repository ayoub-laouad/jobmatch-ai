from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.matching.skills import get_taxonomy, normalize
from app.modules.profile.models import Certificate, Education, Experience, Profile, Skill

MAX_SKILLS = 100  # CDCF 4.1.2


def _to_month_index(value: str, default: date | None = None) -> int | None:
    """'2021-03' -> index de mois ; '2021' -> janvier 2021 ; '' -> default."""
    if value:
        y, _, m = value.partition("-")
        return int(y) * 12 + (int(m) - 1 if m else 0)
    if default:
        return default.year * 12 + default.month - 1
    return None


def years_of_experience(experiences: list[Experience]) -> float:
    """Années d'expérience en fusionnant les périodes qui se chevauchent."""
    today = date.today()
    intervals = []
    for e in experiences:
        start = _to_month_index(e.start_date)
        end = _to_month_index(e.end_date, today if e.current or not e.end_date else None)
        if start is not None and end is not None and end >= start:
            intervals.append((start, end + 1))
    intervals.sort()
    total, cur_start, cur_end = 0, None, None
    for s, e in intervals:
        if cur_end is None or s > cur_end:
            if cur_end is not None:
                total += cur_end - cur_start
            cur_start, cur_end = s, e
        else:
            cur_end = max(cur_end, e)
    if cur_end is not None:
        total += cur_end - cur_start
    return round(total / 12, 1)


@dataclass
class FullProfile:
    profile: Profile
    skills: list[Skill]
    experiences: list[Experience]
    education: list[Education]
    certificates: list[Certificate]

    @property
    def years(self) -> float:
        return years_of_experience(self.experiences)

    @property
    def completeness(self) -> int:
        p = self.profile
        checks = [
            bool(p.first_name and p.last_name), bool(p.email), bool(p.phone), bool(p.city or p.country),
            bool(p.headline), bool(p.summary), len(self.skills) >= 5, bool(self.experiences),
            bool(self.education), bool(p.desired_titles), bool(p.languages or any(s.category == "language" for s in self.skills)),
        ]
        return round(100 * sum(checks) / len(checks))


def load_full_profile(db: Session, user_id: int) -> FullProfile:
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
    if profile is None:  # sécurité : profil créé à l'inscription, mais on reste robuste
        profile = Profile(user_id=user_id)
        db.add(profile)
        db.commit()

    def rows(model, order):
        return list(db.scalars(select(model).where(model.user_id == user_id).order_by(*order)))

    return FullProfile(
        profile=profile,
        skills=rows(Skill, [Skill.category, Skill.name]),
        experiences=rows(Experience, [Experience.current.desc(), Experience.start_date.desc()]),
        education=rows(Education, [Education.current.desc(), Education.start_date.desc()]),
        certificates=rows(Certificate, [Certificate.issued_date.desc()]),
    )


def add_skill(db: Session, user_id: int, name: str, level: str = "intermediate", category: str | None = None,
              source: str = "manual", *, upsert: bool = False) -> Skill:
    tax = get_taxonomy()
    canonical = tax.canonical_or_self(name)
    key = normalize(canonical)
    existing = db.scalar(select(Skill).where(Skill.user_id == user_id, Skill.normalized == key))
    if existing:
        if upsert:
            existing.level = level
            return existing
        raise HTTPException(status.HTTP_409_CONFLICT, f"La compétence « {canonical} » est déjà dans ton profil")
    count = len(db.scalars(select(Skill.id).where(Skill.user_id == user_id)).all())
    if count >= MAX_SKILLS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Maximum {MAX_SKILLS} compétences par profil")
    skill = Skill(user_id=user_id, name=canonical, normalized=key, level=level,
                  category=category or tax.category(canonical), source=source)
    db.add(skill)
    db.flush()  # rend la compétence visible aux requêtes suivantes de la même transaction
    return skill


def skill_suggestions(fp: FullProfile) -> list[dict]:
    """Compétences probables mais absentes du profil (CDCF 4.1.6) : à valider par l'utilisateur."""
    tax = get_taxonomy()
    owned = {s.normalized for s in fp.skills}
    out: dict[str, dict] = {}
    for name in sorted(tax.implied([s.name for s in fp.skills])):
        if normalize(name) not in owned:
            sources = [s.name for s in fp.skills if name in tax.implied([s.name])]
            out[name] = {"name": name, "category": tax.category(name),
                         "reason": f"Impliquée par {', '.join(sources[:3])}"}
    texts = [(f"{e.title} {e.description}", f"Mentionnée dans l'expérience « {e.title} »") for e in fp.experiences]
    texts += [(f"{e.degree} {e.field} {e.description}", f"Mentionnée dans la formation « {e.school} »") for e in fp.education]
    texts += [(c.name, f"Liée au certificat « {c.name} »") for c in fp.certificates]
    texts.append((f"{fp.profile.headline} {fp.profile.summary}", "Mentionnée dans ton résumé"))
    for text, reason in texts:
        for name in tax.detect(text):
            if normalize(name) not in owned and name not in out:
                out[name] = {"name": name, "category": tax.category(name), "reason": reason}
    return list(out.values())[:30]
