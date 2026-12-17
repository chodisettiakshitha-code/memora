import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import settings
from app.database import get_db
from app.models import LearningSession, StudyMaterial, Subject, Subtopic, Topic, User
from app.schemas import ConfirmTopicsRequest, NotesUploadRequest
from app.services.document_processor import extract_text_from_file, identify_topics_and_subtopics
from app.services.prediction_engine import predict_topic_retention
from app.services.revision_planner import update_adaptive_schedule_for_topic


router = APIRouter(prefix="/api/materials", tags=["Study Materials"])

ALLOWED_EXTENSIONS = {"pdf", "ppt", "pptx", "docx", "doc", "txt", "md"}


def _serialize_material(m: StudyMaterial, db: Session) -> dict:
    extracted = []
    try:
        extracted = json.loads(m.extracted_structure_json or "[]")
    except Exception:
        extracted = []
    confirmed_topics = (
        db.query(Topic)
        .filter(Topic.study_material_id == m.id, Topic.user_id == m.user_id, Topic.is_confirmed.is_(True))
        .all()
    )
    subj = db.query(Subject).filter(Subject.id == m.subject_id).first() if m.subject_id else None
    return {
        "id": m.id,
        "title": m.title,
        "file_name": m.file_name,
        "file_type": m.file_type,
        "file_size": m.file_size,
        "subject_id": m.subject_id,
        "subject_name": subj.name if subj else None,
        "processing_status": m.processing_status,
        "error_message": m.error_message,
        "extracted_topics": extracted,
        "selected_topics": [{"id": t.id, "name": t.name, "learning_date": t.learning_date.isoformat()} for t in confirmed_topics],
        "text_preview": (m.raw_text or "")[:600],
        "uploaded_at": m.uploaded_at.isoformat(),
    }


@router.get("")
def list_materials(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    materials = (
        db.query(StudyMaterial)
        .filter(StudyMaterial.user_id == current_user.id)
        .order_by(StudyMaterial.uploaded_at.desc())
        .all()
    )
    return [_serialize_material(m, db) for m in materials]


@router.post("/upload")
async def upload_study_material(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    subject_id: Optional[int] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided.")

    ext = Path(file.filename).suffix.lower().lstrip(".")
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '.{ext}'. Allowed: PDF, PPT, PPTX, DOCX, TXT.",
        )

    if subject_id:
        subj = db.query(Subject).filter(Subject.id == subject_id, Subject.user_id == current_user.id).first()
        if not subj:
            raise HTTPException(status_code=404, detail="Selected subject not found.")

    user_dir = Path(settings.UPLOAD_DIR) / f"user_{current_user.id}"
    user_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex}_{Path(file.filename).name}"
    dest_path = user_dir / safe_name

    content_bytes = await file.read()
    if not content_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content_bytes) > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 25 MB limit.")

    dest_path.write_bytes(content_bytes)

    material = StudyMaterial(
        user_id=current_user.id,
        subject_id=subject_id,
        title=(title or Path(file.filename).stem).strip(),
        file_name=Path(file.filename).name,
        file_type=ext,
        file_path=str(dest_path),
        file_size=len(content_bytes),
        processing_status="processing",
    )
    db.add(material)
    db.commit()
    db.refresh(material)

    try:
        raw_text, raw_blocks = extract_text_from_file(str(dest_path), ext)
        if not raw_text.strip():
            material.processing_status = "failed"
            material.error_message = "No readable text found in document (scanned image PDF without OCR text)."
            db.commit()
            raise HTTPException(status_code=422, detail=material.error_message)

        extracted_topics = identify_topics_and_subtopics(raw_text, raw_blocks)
        material.raw_text = raw_text
        material.extracted_structure_json = json.dumps(extracted_topics)
        material.processing_status = "processed"
        db.commit()
        db.refresh(material)
    except HTTPException:
        raise
    except Exception as exc:
        material.processing_status = "failed"
        material.error_message = str(exc)
        db.commit()
        raise HTTPException(status_code=422, detail=f"Failed to process document: {exc}")

    return _serialize_material(material, db)


@router.post("/notes")
def upload_study_notes(
    payload: NotesUploadRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.subject_id:
        subj = db.query(Subject).filter(Subject.id == payload.subject_id, Subject.user_id == current_user.id).first()
        if not subj:
            raise HTTPException(status_code=404, detail="Selected subject not found.")

    from app.services.document_processor import _segment_plain_text
    raw_text = payload.content.strip()
    raw_blocks = _segment_plain_text(raw_text)
    extracted_topics = identify_topics_and_subtopics(raw_text, raw_blocks)

    material = StudyMaterial(
        user_id=current_user.id,
        subject_id=payload.subject_id,
        title=payload.title.strip(),
        file_name=f"{payload.title.strip()[:40]}.notes.txt",
        file_type="notes",
        file_size=len(raw_text.encode("utf-8")),
        raw_text=raw_text,
        extracted_structure_json=json.dumps(extracted_topics),
        processing_status="processed",
    )
    db.add(material)
    db.commit()
    db.refresh(material)
    return _serialize_material(material, db)


@router.post("/{material_id}/confirm-topics")
def confirm_studied_topics(
    material_id: int,
    payload: ConfirmTopicsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    IMPORTANT: Only topics explicitly selected and confirmed by the student enter their learning history.
    """
    material = (
        db.query(StudyMaterial)
        .filter(StudyMaterial.id == material_id, StudyMaterial.user_id == current_user.id)
        .first()
    )
    if not material:
        raise HTTPException(status_code=404, detail="Study material not found.")

    created_topics = []
    for item in payload.topics:
        subj_id = item.subject_id or material.subject_id
        if subj_id:
            subj = db.query(Subject).filter(Subject.id == subj_id, Subject.user_id == current_user.id).first()
            if not subj:
                subj_id = None

        learn_dt = item.learning_date
        if learn_dt.tzinfo is None:
            learn_dt = learn_dt.replace(tzinfo=timezone.utc)

        topic = Topic(
            user_id=current_user.id,
            subject_id=subj_id,
            study_material_id=material.id,
            name=item.name.strip(),
            description=item.description.strip(),
            source_excerpt=item.source_excerpt.strip() or material.raw_text[:2500],
            learning_date=learn_dt,
            is_confirmed=True,
            status="active",
            data_status="collecting_learning_data",
        )
        db.add(topic)
        db.commit()
        db.refresh(topic)

        for idx, st_title in enumerate(item.subtopics):
            if st_title.strip():
                db.add(Subtopic(
                    topic_id=topic.id,
                    title=st_title.strip(),
                    content_summary="",
                    is_completed=False,
                    order_index=idx,
                ))

        db.add(LearningSession(
            user_id=current_user.id,
            topic_id=topic.id,
            session_type="initial_study",
            duration_minutes=30,
            notes=f"Confirmed from uploaded material: {material.title}",
            completed=True,
            session_date=learn_dt,
        ))
        db.commit()

        # Run initial baseline calculation & adaptive revision schedule
        predict_topic_retention(db, topic, persist_record=False)
        update_adaptive_schedule_for_topic(db, topic)

        created_topics.append({
            "id": topic.id,
            "name": topic.name,
            "learning_date": topic.learning_date.isoformat(),
            "data_status": topic.data_status,
        })

    material.processing_status = "confirmed"
    db.commit()

    return {
        "material_id": material.id,
        "confirmed_count": len(created_topics),
        "topics": created_topics,
    }


@router.delete("/{material_id}")
def delete_material(
    material_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    material = (
        db.query(StudyMaterial)
        .filter(StudyMaterial.id == material_id, StudyMaterial.user_id == current_user.id)
        .first()
    )
    if not material:
        raise HTTPException(status_code=404, detail="Study material not found.")
    if material.file_path and Path(material.file_path).exists():
        try:
            Path(material.file_path).unlink()
        except Exception:
            pass
    db.delete(material)
    db.commit()
    return {"deleted": True}
