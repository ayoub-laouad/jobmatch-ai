from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

from app.modules.auth.deps import DB, CurrentUser
from app.modules.matching.skills import get_taxonomy
from app.modules.profile import schemas as sc
from app.modules.profile.models import Certificate, Education, Experience, Skill
from app.modules.profile.service import add_skill, load_full_profile, skill_suggestions

router = APIRouter(prefix="/profile", tags=["profile"])


def _full_out(fp) -> sc.FullProfileOut:
    return sc.FullProfileOut(
        profile=sc.ProfileOut.model_validate(fp.profile),
        skills=[sc.SkillOut.model_validate(s) for s in fp.skills],
        experiences=[sc.ExperienceOut.model_validate(e) for e in fp.experiences],
        education=[sc.EducationOut.model_validate(e) for e in fp.education],
        certificates=[sc.CertificateOut.model_validate(c) for c in fp.certificates],
        completeness=fp.completeness,
        years_of_experience=fp.years,
    )


@router.get("", response_model=sc.FullProfileOut)
def get_profile(db: DB, user: CurrentUser):
    return _full_out(load_full_profile(db, user.id))


@router.put("", response_model=sc.FullProfileOut)
def update_profile(data: sc.ProfileIn, db: DB, user: CurrentUser):
    fp = load_full_profile(db, user.id)
    for k, v in data.model_dump().items():
        setattr(fp.profile, k, v)
    db.commit()
    return _full_out(load_full_profile(db, user.id))


# --- Compétences -------------------------------------------------------
@router.post("/skills", response_model=sc.SkillOut, status_code=status.HTTP_201_CREATED)
def create_skill(data: sc.SkillIn, db: DB, user: CurrentUser):
    skill = add_skill(db, user.id, data.name, data.level, data.category)
    db.commit()
    return skill


class SkillUpdate(BaseModel):
    level: sc.Level


@router.patch("/skills/{skill_id}", response_model=sc.SkillOut)
def update_skill(skill_id: int, data: SkillUpdate, db: DB, user: CurrentUser):
    skill = _owned(db, Skill, skill_id, user.id)
    skill.level = data.level
    db.commit()
    return skill


@router.delete("/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_skill(skill_id: int, db: DB, user: CurrentUser):
    db.delete(_owned(db, Skill, skill_id, user.id))
    db.commit()


@router.get("/skills/suggestions", response_model=list[sc.SkillSuggestion])
def suggestions(db: DB, user: CurrentUser):
    return skill_suggestions(load_full_profile(db, user.id))


@router.get("/skills/search")
def search_skills(q: str = Query(min_length=1, max_length=50)):
    """Autocomplétion à partir du référentiel."""
    return get_taxonomy().search(q)


# --- Expériences, formations, certificats : CRUD générique ----------------
def _owned(db, model, item_id: int, user_id: int):
    item = db.get(model, item_id)
    if item is None or item.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Élément introuvable")
    return item


def _register_crud(path: str, model, schema_in, schema_out):
    @router.post(f"/{path}", response_model=schema_out, status_code=status.HTTP_201_CREATED,
                 name=f"create_{path}")
    def create(data: schema_in, db: DB, user: CurrentUser):  # type: ignore[valid-type]
        item = model(user_id=user.id, **data.model_dump())
        db.add(item)
        db.commit()
        return item

    @router.put(f"/{path}/{{item_id}}", response_model=schema_out, name=f"update_{path}")
    def update(item_id: int, data: schema_in, db: DB, user: CurrentUser):  # type: ignore[valid-type]
        item = _owned(db, model, item_id, user.id)
        for k, v in data.model_dump().items():
            setattr(item, k, v)
        db.commit()
        return item

    @router.delete(f"/{path}/{{item_id}}", status_code=status.HTTP_204_NO_CONTENT, name=f"delete_{path}")
    def delete(item_id: int, db: DB, user: CurrentUser):
        db.delete(_owned(db, model, item_id, user.id))
        db.commit()


_register_crud("experiences", Experience, sc.ExperienceIn, sc.ExperienceOut)
_register_crud("education", Education, sc.EducationIn, sc.EducationOut)
_register_crud("certificates", Certificate, sc.CertificateIn, sc.CertificateOut)

