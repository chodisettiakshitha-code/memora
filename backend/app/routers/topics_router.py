from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import (
    Assessment,
    LearningSession,
    RetentionRecord,
    RevisionSchedule,
    StudyMaterial,
    Subject,
    Subtopic,
    Topic,
    User,
)
from app.schemas import LearningSessionCreate, SubtopicCreate, SubtopicUpdate, TopicCreate, TopicUpdate
from app.services.concept_graph import get_concept_graph
from app.services.forgetting_risk import compute_topic_forgetting_risk
from app.services.prediction_engine import predict_topic_retention
from app.services.revision_planner import update_adaptive_schedule_for_topic


router = APIRouter(prefix="/api/topics", tags=["Topics"])


def _serialize_topic(topic: Topic, db: Session, include_details: bool = False) -> dict:
    subj = db.query(Subject).filter(Subject.id == topic.subject_id).first() if topic.subject_id else None
    mat = db.query(StudyMaterial).filter(StudyMaterial.id == topic.study_material_id).first() if topic.study_material_id else None
    subtopics = db.query(Subtopic).filter(Subtopic.topic_id == topic.id).order_by(Subtopic.order_index).all()
    assessments_count = (
        db.query(Assessment)
        .filter(Assessment.topic_id == topic.id, Assessment.status == "completed")
        .count()
    )
    revisions_count = (
        db.query(RevisionSchedule)
        .filter(RevisionSchedule.topic_id == topic.id, RevisionSchedule.status == "completed")
        .count()
    )

    data = {
        "id": topic.id,
        "name": topic.name,
        "subject_id": topic.subject_id,
        "subject_name": subj.name if subj else "General",
        "subject_color": subj.color if subj else "#6558E8",
        "study_material_id": topic.study_material_id,
        "study_material_title": mat.title if mat else None,
        "description": topic.description,
        "learning_date": topic.learning_date.isoformat(),
        "status": topic.status,
        "initial_score": topic.initial_score,
        "latest_score": topic.latest_score,
        "current_retention": topic.current_retention,
        "predicted_future_retention": topic.predicted_future_retention,
        "retention_confidence": topic.retention_confidence,
        "retention_uncertainty": topic.retention_uncertainty,
        "forgetting_rate": topic.forgetting_rate,
        "bkt_mastery": topic.bkt_mastery,
        "data_status": topic.data_status,
        "last_revised_at": topic.last_revised_at.isoformat() if topic.last_revised_at else None,
        "assessments_count": assessments_count,
        "revisions_count": revisions_count,
        "subtopics": [
            {
                "id": st.id,
                "title": st.title,
                "content_summary": st.content_summary,
                "is_completed": st.is_completed,
            }
            for st in subtopics
        ],
        "created_at": topic.created_at.isoformat(),
    }

    if include_details:
        prediction = predict_topic_retention(db, topic, persist_record=False)
        assessments = (
            db.query(Assessment)
            .filter(Assessment.topic_id == topic.id, Assessment.user_id == topic.user_id)
            .order_by(Assessment.created_at.desc())
            .all()
        )
        retention_history = (
            db.query(RetentionRecord)
            .filter(RetentionRecord.topic_id == topic.id, RetentionRecord.user_id == topic.user_id)
            .order_by(RetentionRecord.recorded_at.asc())
            .all()
        )
        sessions = (
            db.query(LearningSession)
            .filter(LearningSession.topic_id == topic.id, LearningSession.user_id == topic.user_id)
            .order_by(LearningSession.session_date.desc())
            .all()
        )
        revisions = (
            db.query(RevisionSchedule)
            .filter(RevisionSchedule.topic_id == topic.id, RevisionSchedule.user_id == topic.user_id)
            .order_by(RevisionSchedule.recommended_date.desc())
            .all()
        )
        related = (
            db.query(Topic)
            .filter(
                Topic.user_id == topic.user_id,
                Topic.id != topic.id,
                Topic.subject_id == topic.subject_id,
                Topic.is_confirmed.is_(True),
            )
            .limit(4)
            .all()
        )

        # Build unified learning timeline
        timeline = [
            {
                "type": "learned",
                "title": f"Studied {topic.name}",
                "detail": "Topic confirmed in learning history",
                "date": topic.learning_date.isoformat(),
            }
        ]
        for a in assessments:
            if a.status == "completed":
                timeline.append({
                    "type": "assessment",
                    "title": f"{a.assessment_type.replace('_', ' ').title()} Assessment",
                    "detail": f"Scored {a.score_percent:.0f}% ({a.correct_count}/{a.total_questions})",
                    "date": (a.completed_at or a.created_at).isoformat(),
                })
        for s in sessions:
            if s.session_type != "initial_study":
                timeline.append({
                    "type": "session",
                    "title": f"{s.session_type.replace('_', ' ').title()} Session",
                    "detail": f"{s.duration_minutes} mins" + (f" — {s.notes}" if s.notes else ""),
                    "date": s.session_date.isoformat(),
                })
        timeline.sort(key=lambda x: x["date"], reverse=True)

        data["source_excerpt"] = topic.source_excerpt
        data["material_full_text"] = mat.raw_text[:6000] if mat else topic.source_excerpt
        data["prediction_details"] = prediction
        data["assessments"] = [
            {
                "id": a.id,
                "assessment_type": a.assessment_type,
                "difficulty": a.difficulty,
                "score_percent": a.score_percent,
                "correct_count": a.correct_count,
                "total_questions": a.total_questions,
                "avg_response_time_sec": a.avg_response_time_sec,
                "status": a.status,
                "created_at": a.created_at.isoformat(),
                "completed_at": a.completed_at.isoformat() if a.completed_at else None,
            }
            for a in assessments
        ]
        data["retention_history"] = [
            {
                "id": r.id,
                "recorded_at": r.recorded_at.isoformat(),
                "estimated_retention": r.estimated_retention,
                "predicted_next_score": r.predicted_next_score,
                "confidence": r.confidence,
                "uncertainty": r.uncertainty,
                "model_used": r.model_used,
            }
            for r in retention_history
        ]
        data["revision_history"] = [
            {
                "id": rev.id,
                "recommended_date": rev.recommended_date.isoformat(),
                "priority": rev.priority,
                "reason": rev.reason,
                "status": rev.status,
                "completed_at": rev.completed_at.isoformat() if rev.completed_at else None,
            }
            for rev in revisions
        ]
        data["sessions"] = [
            {
                "id": s.id,
                "session_type": s.session_type,
                "duration_minutes": s.duration_minutes,
                "notes": s.notes,
                "completed": s.completed,
                "session_date": s.session_date.isoformat(),
            }
            for s in sessions
        ]
        data["related_concepts"] = [
            {
                "id": r.id,
                "name": r.name,
                "current_retention": r.current_retention,
                "data_status": r.data_status,
            }
            for r in related
        ]
        data["timeline"] = timeline
        data["forgetting_risk"] = compute_topic_forgetting_risk(db, topic)
        subj_graph = get_concept_graph(db, topic.user_id, subject_id=topic.subject_id)
        data["dependency_impact"] = [
            alert for alert in subj_graph["impact_alerts"]
            if alert["foundation_topic_id"] == topic.id
            or any(a["topic_id"] == topic.id for a in alert["affected_concepts"])
        ]

    return data


@router.get("")
def list_topics(
    subject_id: Optional[int] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Topic).filter(Topic.user_id == current_user.id, Topic.is_confirmed.is_(True))
    if subject_id:
        q = q.filter(Topic.subject_id == subject_id)
    if status:
        q = q.filter(Topic.status == status)
    if search:
        q = q.filter(Topic.name.ilike(f"%{search.strip()}%"))

    topics = q.order_by(Topic.updated_at.desc()).all()
    return [_serialize_topic(t, db) for t in topics]


@router.post("")
def create_topic(
    payload: TopicCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.subject_id:
        subj = db.query(Subject).filter(Subject.id == payload.subject_id, Subject.user_id == current_user.id).first()
        if not subj:
            raise HTTPException(status_code=404, detail="Subject not found.")

    learn_dt = payload.learning_date or datetime.now(timezone.utc)
    if learn_dt.tzinfo is None:
        learn_dt = learn_dt.replace(tzinfo=timezone.utc)

    topic = Topic(
        user_id=current_user.id,
        subject_id=payload.subject_id,
        study_material_id=payload.study_material_id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        source_excerpt=payload.source_excerpt.strip() or payload.description.strip() or payload.name.strip(),
        learning_date=learn_dt,
        is_confirmed=True,
        status="active",
        data_status="collecting_learning_data",
    )
    db.add(topic)
    db.commit()
    db.refresh(topic)

    for idx, st_title in enumerate(payload.subtopics):
        if st_title.strip():
            db.add(Subtopic(topic_id=topic.id, title=st_title.strip(), order_index=idx))

    db.add(LearningSession(
        user_id=current_user.id,
        topic_id=topic.id,
        session_type="initial_study",
        duration_minutes=30,
        notes="Manually added topic",
        completed=True,
        session_date=learn_dt,
    ))
    db.commit()

    predict_topic_retention(db, topic, persist_record=False)
    update_adaptive_schedule_for_topic(db, topic)

    return _serialize_topic(topic, db, include_details=True)


@router.get("/{topic_id}")
def get_topic_details(
    topic_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    topic = db.query(Topic).filter(Topic.id == topic_id, Topic.user_id == current_user.id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found.")
    return _serialize_topic(topic, db, include_details=True)


@router.put("/{topic_id}")
def update_topic(
    topic_id: int,
    payload: TopicUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    topic = db.query(Topic).filter(Topic.id == topic_id, Topic.user_id == current_user.id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found.")

    if payload.name is not None:
        topic.name = payload.name.strip()
    if payload.subject_id is not None:
        topic.subject_id = payload.subject_id
    if payload.description is not None:
        topic.description = payload.description.strip()
    if payload.source_excerpt is not None:
        topic.source_excerpt = payload.source_excerpt.strip()
    if payload.learning_date is not None:
        dt = payload.learning_date
        topic.learning_date = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    if payload.status is not None:
        topic.status = payload.status

    db.commit()
    db.refresh(topic)
    return _serialize_topic(topic, db)


@router.delete("/{topic_id}")
def delete_topic(
    topic_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    topic = db.query(Topic).filter(Topic.id == topic_id, Topic.user_id == current_user.id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found.")
    db.delete(topic)
    db.commit()
    return {"deleted": True}


@router.post("/{topic_id}/subtopics")
def add_subtopic(
    topic_id: int,
    payload: SubtopicCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    topic = db.query(Topic).filter(Topic.id == topic_id, Topic.user_id == current_user.id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found.")
    count = db.query(Subtopic).filter(Subtopic.topic_id == topic.id).count()
    st = Subtopic(
        topic_id=topic.id,
        title=payload.title.strip(),
        content_summary=payload.content_summary.strip(),
        order_index=count,
    )
    db.add(st)
    db.commit()
    db.refresh(st)
    return {"id": st.id, "title": st.title, "content_summary": st.content_summary, "is_completed": st.is_completed}


@router.put("/{topic_id}/subtopics/{subtopic_id}")
def update_subtopic(
    topic_id: int,
    subtopic_id: int,
    payload: SubtopicUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    topic = db.query(Topic).filter(Topic.id == topic_id, Topic.user_id == current_user.id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found.")
    st = db.query(Subtopic).filter(Subtopic.id == subtopic_id, Subtopic.topic_id == topic.id).first()
    if not st:
        raise HTTPException(status_code=404, detail="Subtopic not found.")
    if payload.title is not None:
        st.title = payload.title.strip()
    if payload.content_summary is not None:
        st.content_summary = payload.content_summary.strip()
    if payload.is_completed is not None:
        st.is_completed = payload.is_completed
    db.commit()
    return {"id": st.id, "title": st.title, "content_summary": st.content_summary, "is_completed": st.is_completed}


@router.post("/{topic_id}/sessions")
def log_learning_session(
    topic_id: int,
    payload: LearningSessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    topic = db.query(Topic).filter(Topic.id == topic_id, Topic.user_id == current_user.id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found.")

    s_dt = payload.session_date or datetime.now(timezone.utc)
    if s_dt.tzinfo is None:
        s_dt = s_dt.replace(tzinfo=timezone.utc)

    sess = LearningSession(
        user_id=current_user.id,
        topic_id=topic.id,
        session_type=payload.session_type,
        revision_method=payload.revision_method or "active_recall",
        duration_minutes=payload.duration_minutes,
        notes=payload.notes,
        completed=payload.completed,
        session_date=s_dt,
    )
    db.add(sess)
    if payload.completed and payload.session_type in ("revision", "practice"):
        topic.last_revised_at = s_dt
    db.commit()

    pred = predict_topic_retention(db, topic, persist_record=True)
    update_adaptive_schedule_for_topic(db, topic)

    return {"session_id": sess.id, "prediction": pred}
