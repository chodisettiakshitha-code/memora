from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import ConceptDependency, Topic, User
from app.schemas import (
    DependencyCreateRequest,
    ExperimentConsentRequest,
    WhatIfSimulationRequest,
)
from app.services.concept_graph import auto_infer_dependencies, get_concept_graph
from app.services.experiment_service import (
    enroll_in_experiment,
    get_experiment_status,
    withdraw_from_experiment,
)
from app.services.forgetting_risk import get_all_forgetting_risks
from app.services.model_comparison import evaluate_scientific_models
from app.services.revision_intelligence import analyze_revision_effectiveness
from app.services.what_if_simulator import run_what_if_simulation


router = APIRouter(prefix="/api/research", tags=["Advanced Research"])


@router.get("/overview")
def get_research_overview(
    subject_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    graph = get_concept_graph(db, current_user.id, subject_id=subject_id)
    risks = get_all_forgetting_risks(db, current_user.id)
    revision_intel = analyze_revision_effectiveness(db, current_user.id)
    model_eval = evaluate_scientific_models(db, current_user.id)
    experiment = get_experiment_status(db, current_user.id)

    return {
        "concept_graph": graph,
        "forgetting_risks": risks,
        "revision_intelligence": revision_intel,
        "model_comparison": model_eval,
        "experiment": experiment,
    }


@router.get("/dependencies")
def list_dependencies(
    subject_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_concept_graph(db, current_user.id, subject_id=subject_id)


@router.post("/dependencies")
def create_dependency(
    payload: DependencyCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.prerequisite_topic_id == payload.dependent_topic_id:
        raise HTTPException(status_code=400, detail="A topic cannot depend on itself.")

    prereq = db.query(Topic).filter(Topic.id == payload.prerequisite_topic_id, Topic.user_id == current_user.id).first()
    dep = db.query(Topic).filter(Topic.id == payload.dependent_topic_id, Topic.user_id == current_user.id).first()
    if not prereq or not dep:
        raise HTTPException(status_code=404, detail="One or both topics not found.")

    existing = (
        db.query(ConceptDependency)
        .filter(
            ConceptDependency.user_id == current_user.id,
            ConceptDependency.prerequisite_topic_id == prereq.id,
            ConceptDependency.dependent_topic_id == dep.id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Dependency already exists.")

    edge = ConceptDependency(
        user_id=current_user.id,
        subject_id=dep.subject_id or prereq.subject_id,
        prerequisite_topic_id=prereq.id,
        dependent_topic_id=dep.id,
        strength=payload.strength,
        rationale=payload.rationale.strip() or f"'{prereq.name}' is a prerequisite for '{dep.name}'.",
        is_auto_inferred=False,
    )
    db.add(edge)
    db.commit()
    return get_concept_graph(db, current_user.id)


@router.post("/dependencies/auto-infer")
def infer_dependencies(
    subject_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    added = auto_infer_dependencies(db, current_user.id, subject_id=subject_id)
    graph = get_concept_graph(db, current_user.id, subject_id=subject_id)
    return {"added_count": added, **graph}


@router.delete("/dependencies/{edge_id}")
def delete_dependency(
    edge_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    edge = (
        db.query(ConceptDependency)
        .filter(ConceptDependency.id == edge_id, ConceptDependency.user_id == current_user.id)
        .first()
    )
    if not edge:
        raise HTTPException(status_code=404, detail="Dependency edge not found.")
    db.delete(edge)
    db.commit()
    return {"deleted": True}


@router.get("/risk-predictions")
def get_risk_predictions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_all_forgetting_risks(db, current_user.id)


@router.post("/what-if")
def simulate_what_if(
    payload: WhatIfSimulationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return run_what_if_simulation(
            db=db,
            user_id=current_user.id,
            topic_id=payload.topic_id,
            scenario=payload.scenario,
            days_ahead=payload.days_ahead,
            practice_count=payload.practice_count,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/revision-effectiveness")
def get_revision_effectiveness(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return analyze_revision_effectiveness(db, current_user.id)


@router.get("/model-comparison")
def get_model_comparison(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return evaluate_scientific_models(db, current_user.id)


@router.get("/experiment")
def read_experiment_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_experiment_status(db, current_user.id)


@router.post("/experiment/consent")
def consent_experiment(
    payload: ExperimentConsentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return enroll_in_experiment(
            db=db,
            user_id=current_user.id,
            consent_given=payload.consent_given,
            preferred_arm=payload.preferred_arm,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/experiment/withdraw")
def withdraw_experiment(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return withdraw_from_experiment(db, current_user.id)
