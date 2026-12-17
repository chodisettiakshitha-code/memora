from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Subject, User
from app.schemas import OnboardingRequest, SubjectCreate, UserResponse


router = APIRouter(prefix="/api", tags=["Onboarding & Subjects"])


@router.post("/onboarding", response_model=UserResponse)
def complete_onboarding(
    payload: OnboardingRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.full_name = payload.full_name.strip()
    current_user.education_level = payload.education_level.strip()
    current_user.course_branch = payload.course_branch.strip()
    current_user.learning_goals = payload.learning_goals.strip()
    current_user.onboarding_completed = True

    existing_names = {
        s.name.lower()
        for s in db.query(Subject).filter(Subject.user_id == current_user.id).all()
    }
    for subj in payload.subjects:
        clean_name = subj.name.strip()
        if clean_name and clean_name.lower() not in existing_names:
            db.add(Subject(
                user_id=current_user.id,
                name=clean_name,
                color=subj.color or "#6558E8",
                description=subj.description,
            ))
            existing_names.add(clean_name.lower())

    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.get("/subjects")
def list_subjects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subjects = (
        db.query(Subject)
        .filter(Subject.user_id == current_user.id)
        .order_by(Subject.created_at.asc())
        .all()
    )
    return [
        {
            "id": s.id,
            "name": s.name,
            "color": s.color,
            "description": s.description,
            "topic_count": len([t for t in s.topics if t.is_confirmed]),
            "created_at": s.created_at.isoformat(),
        }
        for s in subjects
    ]


@router.post("/subjects")
def create_subject(
    payload: SubjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Subject)
        .filter(Subject.user_id == current_user.id, Subject.name.ilike(payload.name.strip()))
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Subject already exists.")
    subj = Subject(
        user_id=current_user.id,
        name=payload.name.strip(),
        color=payload.color or "#6558E8",
        description=payload.description,
    )
    db.add(subj)
    db.commit()
    db.refresh(subj)
    return {
        "id": subj.id,
        "name": subj.name,
        "color": subj.color,
        "description": subj.description,
        "topic_count": 0,
    }


@router.delete("/subjects/{subject_id}")
def delete_subject(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subj = db.query(Subject).filter(Subject.id == subject_id, Subject.user_id == current_user.id).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found.")
    db.delete(subj)
    db.commit()
    return {"deleted": True}
