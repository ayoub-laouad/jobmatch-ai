from fastapi import APIRouter, HTTPException, UploadFile, status

from app.core.config import get_settings
from app.modules.auth.deps import DB, CurrentUser
from app.modules.cv.extractor import extract_profile
from app.modules.cv.parser import CVParseError, extract_text
from app.modules.cv.schemas import CVApplyIn, CVDraft
from app.modules.matching.skills import get_taxonomy, normalize
from app.modules.profile.models import Certificate, Education, Experience
from app.modules.profile.router import _full_out
from app.modules.profile.schemas import FullProfileOut
from app.modules.profile.service import MAX_SKILLS, add_skill, load_full_profile

router = APIRouter(prefix="/cv", tags=["cv"])


@router.post("/parse", response_model=CVDraft)
async def parse_cv(file: UploadFile, user: CurrentUser):
    """Analyse un CV et renvoie un BROUILLON : rien n'est enregistré avant validation par l'utilisateur."""
    max_bytes = get_settings().max_cv_size_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            f"Fichier trop volumineux (max {get_settings().max_cv_size_mb} Mo)")
    try:
        text = extract_text(file.filename or "", data)
    except CVParseError as e:
        raise HTTPException(422, str(e)) from e
    return extract_profile(text)


@router.post("/apply", response_model=FullProfileOut)
def apply_cv(data: CVApplyIn, db: DB, user: CurrentUser):
    fp = load_full_profile(db, user.id)
    p = fp.profile
    for key, value in data.personal.model_dump().items():
        if value and (data.overwrite_personal or not getattr(p, key)):
            setattr(p, key, value)
    if data.languages:
        existing = {normalize(lang.get("name", "")) for lang in (p.languages or [])}
        p.languages = list(p.languages or []) + [
            lang.model_dump() for lang in data.languages if normalize(lang.name) not in existing]

    tax = get_taxonomy()
    owned_keys = {sk.normalized for sk in fp.skills}
    for s in data.skills:
        k = tax.key(s.name)
        if k in owned_keys:  # déjà dans le profil : on garde le niveau choisi par l'utilisateur
            continue
        if len(owned_keys) >= MAX_SKILLS:
            break
        add_skill(db, user.id, s.name, s.level, s.category if s.category != "other" else None, source="cv")
        owned_keys.add(k)

    def key(*parts):
        return "|".join(normalize(x) for x in parts)

    known_exp = {key(e.title, e.company, e.start_date) for e in fp.experiences}
    for e in data.experiences:
        if key(e.title, e.company, e.start_date) not in known_exp:
            db.add(Experience(user_id=user.id, **e.model_dump()))
    known_edu = {key(e.school, e.degree, e.start_date) for e in fp.education}
    for e in data.education:
        if key(e.school, e.degree, e.start_date) not in known_edu:
            db.add(Education(user_id=user.id, **e.model_dump()))
    known_cert = {key(c.name, c.issuer) for c in fp.certificates}
    for c in data.certificates:
        if key(c.name, c.issuer) not in known_cert:
            db.add(Certificate(user_id=user.id, **c.model_dump()))
    db.commit()
    return _full_out(load_full_profile(db, user.id))
