import re
from collections import deque
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy.orm import Session

from app.models import ConceptDependency, Subject, Topic


# Canonical prerequisite ordering ladders across common STEM curricula
CURRICULAR_LADDERS: List[List[str]] = [
    ["variables", "data types", "conditions", "loops", "functions", "lists", "recursion", "oop", "classes", "methods"],
    ["linear regression", "gradient descent", "regularization", "bias-variance", "neural network", "backpropagation"],
    ["arrays", "linked list", "stacks", "queues", "trees", "graphs", "dynamic programming", "dijkstra", "shortest path"],
    ["processes", "threads", "cpu scheduling", "synchronization", "deadlocks", "virtual memory", "paging", "tlb"],
    ["er model", "relational algebra", "sql", "normalization", "3nf", "indexing", "b-tree", "transactions"],
]


def _ladder_rank(topic_name: str) -> Optional[Tuple[int, int]]:
    lower = topic_name.lower()
    for ladder_idx, terms in enumerate(CURRICULAR_LADDERS):
        for pos, term in enumerate(terms):
            if term in lower:
                return (ladder_idx, pos)
    return None


def _token_overlap(a: str, b: str) -> float:
    ta = {w for w in re.findall(r"[a-z]{4,}", a.lower())}
    tb = {w for w in re.findall(r"[a-z]{4,}", b.lower())}
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(min(len(ta), len(tb)), 1)


def auto_infer_dependencies(db: Session, user_id: int, subject_id: Optional[int] = None) -> int:
    """
    Infer prerequisite -> dependent edges within a subject from:
    1) Canonical curricular ladders (e.g., Variables -> Conditions -> Loops -> Functions -> OOP)
    2) Chronological learning order + shared conceptual terminology in study material
    Never duplicates existing user-defined or inferred edges.
    """
    q = db.query(Topic).filter(Topic.user_id == user_id, Topic.is_confirmed.is_(True))
    if subject_id:
        q = q.filter(Topic.subject_id == subject_id)
    topics = q.order_by(Topic.learning_date.asc(), Topic.id.asc()).all()

    by_subject: Dict[Optional[int], List[Topic]] = {}
    for t in topics:
        by_subject.setdefault(t.subject_id, []).append(t)

    existing_pairs: Set[Tuple[int, int]] = {
        (e.prerequisite_topic_id, e.dependent_topic_id)
        for e in db.query(ConceptDependency).filter(ConceptDependency.user_id == user_id).all()
    }

    added = 0
    for subj_id, subj_topics in by_subject.items():
        if len(subj_topics) < 2:
            continue

        # Sort by ladder rank if available, else learning_date
        for i in range(len(subj_topics)):
            for j in range(i + 1, len(subj_topics)):
                t1, t2 = subj_topics[i], subj_topics[j]
                if (t1.id, t2.id) in existing_pairs or (t2.id, t1.id) in existing_pairs:
                    continue

                r1 = _ladder_rank(t1.name)
                r2 = _ladder_rank(t2.name)
                overlap = _token_overlap(
                    f"{t1.name} {t1.description} {t1.source_excerpt[:400]}",
                    f"{t2.name} {t2.description} {t2.source_excerpt[:400]}",
                )

                prereq, dep, strength, rationale = None, None, 0.0, ""
                if r1 and r2 and r1[0] == r2[0] and r1[1] != r2[1]:
                    if r1[1] < r2[1]:
                        prereq, dep = t1, t2
                    else:
                        prereq, dep = t2, t1
                    strength = 0.85
                    rationale = f"Curricular prerequisite progression: '{prereq.name}' precedes '{dep.name}'."
                elif overlap >= 0.25:
                    prereq, dep = t1, t2
                    strength = round(min(0.85, 0.55 + overlap * 0.4), 2)
                    rationale = f"Studied earlier ({t1.learning_date.strftime('%Y-%m-%d')}) with shared foundational terminology."

                if prereq and dep:
                    db.add(ConceptDependency(
                        user_id=user_id,
                        subject_id=subj_id,
                        prerequisite_topic_id=prereq.id,
                        dependent_topic_id=dep.id,
                        strength=strength,
                        rationale=rationale,
                        is_auto_inferred=True,
                    ))
                    existing_pairs.add((prereq.id, dep.id))
                    added += 1

    if added > 0:
        db.commit()
    return added


def get_concept_graph(db: Session, user_id: int, subject_id: Optional[int] = None) -> Dict[str, Any]:
    q_topics = db.query(Topic).filter(Topic.user_id == user_id, Topic.is_confirmed.is_(True))
    if subject_id:
        q_topics = q_topics.filter(Topic.subject_id == subject_id)
    topics = q_topics.order_by(Topic.learning_date.asc()).all()

    subjects = {s.id: s for s in db.query(Subject).filter(Subject.user_id == user_id).all()}
    topic_ids = {t.id for t in topics}

    edges = db.query(ConceptDependency).filter(ConceptDependency.user_id == user_id).all()
    filtered_edges = [
        e for e in edges
        if e.prerequisite_topic_id in topic_ids and e.dependent_topic_id in topic_ids
    ]

    nodes = []
    for t in topics:
        subj = subjects.get(t.subject_id)
        ret = t.current_retention
        is_weak = (ret is not None and ret < 68.0) or (t.latest_score is not None and t.latest_score < 65.0)
        nodes.append({
            "id": t.id,
            "name": t.name,
            "subject_id": t.subject_id,
            "subject_name": subj.name if subj else "General",
            "subject_color": subj.color if subj else "#6558E8",
            "current_retention": ret,
            "latest_score": t.latest_score,
            "data_status": t.data_status,
            "is_weak_foundation": is_weak,
            "learning_date": t.learning_date.isoformat(),
        })

    edge_list = [
        {
            "id": e.id,
            "prerequisite_topic_id": e.prerequisite_topic_id,
            "dependent_topic_id": e.dependent_topic_id,
            "strength": e.strength,
            "rationale": e.rationale,
            "is_auto_inferred": e.is_auto_inferred,
        }
        for e in filtered_edges
    ]

    impact_alerts = analyze_dependency_impact(topics, filtered_edges)

    return {
        "nodes": nodes,
        "edges": edge_list,
        "impact_alerts": impact_alerts,
    }


def analyze_dependency_impact(topics: List[Topic], edges: List[ConceptDependency]) -> List[Dict[str, Any]]:
    """
    Knowledge Dependency Impact Analysis:
    When a foundational concept has low retention or weak latest assessment score,
    propagate risk down prerequisite edges to identify dependent concepts requiring reassessment.
    """
    topic_map = {t.id: t for t in topics}
    adj: Dict[int, List[ConceptDependency]] = {}
    for e in edges:
        adj.setdefault(e.prerequisite_topic_id, []).append(e)

    alerts: List[Dict[str, Any]] = []
    for t in topics:
        ret = t.current_retention
        score = t.latest_score
        is_weak = (ret is not None and ret < 70.0) or (score is not None and score < 65.0)
        if not is_weak or t.id not in adj:
            continue

        # BFS downstream dependent concepts
        visited: Set[int] = {t.id}
        queue = deque([(t.id, 1.0, 1)])
        affected: List[Dict[str, Any]] = []

        while queue:
            curr_id, path_strength, depth = queue.popleft()
            for edge in adj.get(curr_id, []):
                dep_id = edge.dependent_topic_id
                if dep_id in visited or dep_id not in topic_map:
                    continue
                visited.add(dep_id)
                dep_topic = topic_map[dep_id]
                cascade_weight = round(path_strength * edge.strength * (0.85 ** (depth - 1)), 2)
                affected.append({
                    "topic_id": dep_topic.id,
                    "topic_name": dep_topic.name,
                    "current_retention": dep_topic.current_retention,
                    "latest_score": dep_topic.latest_score,
                    "impact_weight": cascade_weight,
                    "depth": depth,
                    "recommendation": (
                        f"Reassess '{dep_topic.name}' after revising prerequisite '{t.name}'."
                    ),
                })
                if depth < 3:
                    queue.append((dep_id, cascade_weight, depth + 1))

        if affected:
            alerts.append({
                "foundation_topic_id": t.id,
                "foundation_topic_name": t.name,
                "foundation_retention": ret,
                "foundation_score": score,
                "affected_concepts": sorted(affected, key=lambda x: x["impact_weight"], reverse=True),
                "recommended_action": (
                    f"Revise foundational concept '{t.name}' first, then reassess "
                    + ", ".join(a["topic_name"] for a in affected[:3])
                    + "."
                ),
            })

    return alerts
