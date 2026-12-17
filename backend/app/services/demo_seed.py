import json
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.auth import hash_password
from app.models import (
    Assessment,
    LearningSession,
    Question,
    StudentAnswer,
    StudyMaterial,
    Subject,
    Subtopic,
    Topic,
    User,
)
from app.services.concept_graph import auto_infer_dependencies
from app.services.prediction_engine import predict_topic_retention
from app.services.revision_planner import update_adaptive_schedule_for_topic


DEMO_EMAIL = "demo@memora.ai"


def ensure_demo_account(db: Session) -> User:
    """
    Create or return an isolated, clearly labeled DEMO MODE student account.
    Real registered student accounts never contain sample/demo data.
    """
    existing = db.query(User).filter(User.email == DEMO_EMAIL).first()
    if existing:
        return existing

    now = datetime.now(timezone.utc)
    demo_user = User(
        email=DEMO_EMAIL,
        password_hash=hash_password("DemoMemora2026!"),
        full_name="Aarav Sharma (Demo)",
        education_level="Undergraduate (B.Tech)",
        course_branch="Computer Science & AI",
        learning_goals="Master core algorithms, machine learning foundations, and operating systems with 85%+ long-term retention.",
        onboarding_completed=True,
        theme_preference="light",
        is_demo=True,
    )
    db.add(demo_user)
    db.commit()
    db.refresh(demo_user)

    subjects_data = [
        ("Machine Learning", "#6558E8", "Supervised learning, gradient optimization, and generalization"),
        ("Data Structures & Algorithms", "#16A37A", "Trees, graphs, dynamic programming, and complexity"),
        ("Operating Systems", "#E8A23A", "Scheduling, virtual memory, and concurrency"),
    ]
    subjects = {}
    for name, color, desc in subjects_data:
        s = Subject(user_id=demo_user.id, name=name, color=color, description=desc)
        db.add(s)
        db.commit()
        db.refresh(s)
        subjects[name] = s

    materials_specs = [
        (
            "Machine Learning",
            "Week 3 Lecture Notes: Gradient Descent & Regularization",
            "ml_optimization_notes.txt",
            (
                "Gradient Descent Optimization\n"
                "Gradient descent iteratively updates model parameters in the opposite direction of the loss gradient. "
                "The learning rate alpha controls step size: too large causes divergence, while too small slows convergence. "
                "Stochastic Gradient Descent (SGD) computes updates using mini-batches for faster iteration and noise regularization.\n\n"
                "Bias-Variance Tradeoff and Regularization\n"
                "Underfitting occurs when high bias prevents capturing data patterns. Overfitting occurs when high variance "
                "memorizes training noise. L2 Ridge regularization adds a squared weight penalty to shrink coefficients smoothly, "
                "whereas L1 Lasso adds an absolute penalty that encourages sparse feature selection."
            ),
            [
                ("Gradient Descent & Learning Rate", 12, [92.0, 78.0, 88.0], "Gradient descent iteratively updates model parameters in the opposite direction of the loss gradient. The learning rate alpha controls step size: too large causes divergence, while too small slows convergence. Stochastic Gradient Descent (SGD) computes updates using mini-batches for faster iteration and noise regularization."),
                ("Bias-Variance & Regularization", 16, [85.0, 62.0], "Underfitting occurs when high bias prevents capturing data patterns. Overfitting occurs when high variance memorizes training noise. L2 Ridge regularization adds a squared weight penalty to shrink coefficients smoothly, whereas L1 Lasso adds an absolute penalty that encourages sparse feature selection."),
            ],
        ),
        (
            "Data Structures & Algorithms",
            "Dynamic Programming & Graph Traversal Handbook",
            "dsa_dp_graphs.txt",
            (
                "Dynamic Programming Memoization\n"
                "Dynamic programming solves problems exhibiting optimal substructure and overlapping subproblems. "
                "Top-down memoization caches recursive subproblem results in a hash map or array, while bottom-up tabulation "
                "fills a DP table iteratively in topological order.\n\n"
                "Dijkstra Shortest Path Algorithm\n"
                "Dijkstra's algorithm finds single-source shortest paths in graphs with non-negative edge weights using a min-priority queue. "
                "Its time complexity with a binary heap is O((V + E) log V)."
            ),
            [
                ("Dynamic Programming Memoization", 6, [88.0, 84.0], "Dynamic programming solves problems exhibiting optimal substructure and overlapping subproblems. Top-down memoization caches recursive subproblem results in a hash map or array, while bottom-up tabulation fills a DP table iteratively in topological order."),
                ("Dijkstra Shortest Path Algorithm", 21, [76.0, 52.0], "Dijkstra's algorithm finds single-source shortest paths in graphs with non-negative edge weights using a min-priority queue. Its time complexity with a binary heap is O((V + E) log V)."),
            ],
        ),
        (
            "Operating Systems",
            "Virtual Memory & Paging Systems",
            "os_virtual_memory.txt",
            (
                "Virtual Memory and Page Tables\n"
                "Virtual memory separates logical process addresses from physical RAM frames via page tables managed by the MMU. "
                "A Translation Lookaside Buffer (TLB) caches recent virtual-to-physical translations to avoid extra memory lookups. "
                "Page faults trigger the OS to load missing pages from disk, and thrashing occurs when working sets exceed physical frames."
            ),
            [
                ("Virtual Memory & TLB Paging", 9, [80.0, 71.0], "Virtual memory separates logical process addresses from physical RAM frames via page tables managed by the MMU. A Translation Lookaside Buffer (TLB) caches recent virtual-to-physical translations to avoid extra memory lookups. Page faults trigger the OS to load missing pages from disk, and thrashing occurs when working sets exceed physical frames."),
            ],
        ),
    ]

    for subj_name, title, fname, raw_text, topic_defs in materials_specs:
        subj = subjects[subj_name]
        mat = StudyMaterial(
            user_id=demo_user.id,
            subject_id=subj.id,
            title=title,
            file_name=fname,
            file_type="txt",
            file_size=len(raw_text.encode("utf-8")),
            raw_text=raw_text,
            extracted_structure_json="[]",
            processing_status="confirmed",
            uploaded_at=now - timedelta(days=22),
        )
        db.add(mat)
        db.commit()
        db.refresh(mat)

        for t_name, days_ago, scores, excerpt in topic_defs:
            learn_dt = now - timedelta(days=days_ago)
            topic = Topic(
                user_id=demo_user.id,
                subject_id=subj.id,
                study_material_id=mat.id,
                name=t_name,
                description=excerpt[:220],
                source_excerpt=excerpt,
                learning_date=learn_dt,
                is_confirmed=True,
                last_revised_at=learn_dt + timedelta(days=max(1, days_ago // 2)),
            )
            db.add(topic)
            db.commit()
            db.refresh(topic)

            db.add(Subtopic(topic_id=topic.id, title=f"Core Principles of {t_name}", content_summary=excerpt[:150], is_completed=True, order_index=0))
            db.add(Subtopic(topic_id=topic.id, title=f"Applied Problem Solving", content_summary=excerpt[150:300], is_completed=len(scores) > 2, order_index=1))
            db.add(LearningSession(
                user_id=demo_user.id,
                topic_id=topic.id,
                session_type="initial_study",
                duration_minutes=45,
                notes="Initial confirmed study session",
                completed=True,
                session_date=learn_dt,
            ))

            # Create historical assessments so the ML predictor trains on real sequence
            for idx, sc in enumerate(scores):
                assess_dt = learn_dt + timedelta(days=idx * max(2, days_ago // max(len(scores), 1)))
                total_q = 5
                correct_q = round((sc / 100.0) * total_q)
                assess = Assessment(
                    user_id=demo_user.id,
                    topic_id=topic.id,
                    assessment_type="baseline" if idx == 0 else "adaptive_followup",
                    difficulty="medium" if idx == 0 else "adaptive",
                    generation_mode="local_grounded_nlp",
                    total_questions=total_q,
                    correct_count=correct_q,
                    score_percent=sc,
                    avg_response_time_sec=16.5 + idx * 2.5,
                    status="completed",
                    created_at=assess_dt,
                    completed_at=assess_dt,
                )
                db.add(assess)
                db.commit()
                db.refresh(assess)

                for q_i in range(total_q):
                    is_ok = q_i < correct_q
                    q = Question(
                        assessment_id=assess.id,
                        topic_id=topic.id,
                        question_type="mcq",
                        difficulty="medium",
                        prompt=f"Concept check {q_i + 1} for {t_name} (grounded in {fname})",
                        options_json=json.dumps(["Option A", "Option B", "Option C", "Option D"]),
                        correct_answer="Option A",
                        explanation=excerpt[:180],
                        source_reference=excerpt[:140],
                        concept_tag=t_name[:40],
                        variation_seed=f"demo-{topic.id}-{idx}-{q_i}",
                        order_index=q_i,
                    )
                    db.add(q)
                    db.commit()
                    db.refresh(q)
                    db.add(StudentAnswer(
                        assessment_id=assess.id,
                        question_id=q.id,
                        user_id=demo_user.id,
                        student_answer="Option A" if is_ok else "Option B",
                        is_correct=is_ok,
                        score_fraction=1.0 if is_ok else 0.0,
                        feedback="Verified" if is_ok else "Review excerpt",
                        response_time_sec=15.0 + q_i * 2.0,
                        answered_at=assess_dt,
                    ))

                # Persist a historical retention point at each assessment date
                predict_topic_retention(db, topic, persist_record=True, now=assess_dt)
                if idx == 1:
                    db.add(LearningSession(
                        user_id=demo_user.id,
                        topic_id=topic.id,
                        session_type="revision",
                        revision_method="active_recall" if "Gradient" in t_name else ("quiz_practice" if "Dynamic" in t_name else "notes_review"),
                        duration_minutes=25,
                        notes="Demo mode spaced revision session",
                        completed=True,
                        session_date=assess_dt - timedelta(hours=6),
                    ))

            # Final current-time retention & adaptive revision schedule
            predict_topic_retention(db, topic, persist_record=True, now=now)
            update_adaptive_schedule_for_topic(db, topic)

    auto_infer_dependencies(db, demo_user.id)
    db.commit()
    return demo_user
