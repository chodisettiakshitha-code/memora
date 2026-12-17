import io
import os
import sys
from pathlib import Path

import fitz  # PyMuPDF
import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from pptx import Presentation

# Ensure backend app is importable and uses an isolated test DB
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

TEST_DB_PATH = BACKEND_DIR / "test_memora_e2e.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

Base.metadata.create_all(bind=engine)
client = TestClient(app)


def _create_sample_pdf_bytes() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    text = (
        "Chapter 1: Supervised Learning Foundations\n\n"
        "Linear regression models continuous target variables using weighted feature combinations. "
        "Gradient descent minimizes the mean squared error cost function iteratively.\n\n"
        "Chapter 2: Neural Network Backpropagation\n\n"
        "Backpropagation applies the chain rule of calculus to compute gradients layer by layer. "
        "Activation functions such as ReLU introduce non-linearity into deep networks."
    )
    page.insert_text((50, 72), text, fontsize=12)
    buf = doc.tobytes()
    doc.close()
    return buf


def _create_sample_docx_bytes() -> bytes:
    doc = DocxDocument()
    doc.add_heading("Database Normalization", level=1)
    doc.add_paragraph(
        "Third Normal Form (3NF) eliminates transitive dependencies so non-key attributes depend only on the primary key."
    )
    doc.add_heading("B-Tree Indexing", level=1)
    doc.add_paragraph(
        "B-Tree indexes keep sorted keys in balanced multi-way search trees to support O(log n) range queries."
    )
    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()


def _create_sample_pptx_bytes() -> bytes:
    prs = Presentation()
    slide1 = prs.slides.add_slide(prs.slide_layouts[1])
    slide1.shapes.title.text = "CPU Scheduling Algorithms"
    slide1.placeholders[1].text = (
        "Round Robin scheduling assigns a fixed time quantum to each ready process to ensure fair response time."
    )
    bio = io.BytesIO()
    prs.save(bio)
    return bio.getvalue()


def test_full_memora_workflow():
    # 1. Health check
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"

    # 2. Register Student A & Student B (to verify account isolation)
    r_reg_a = client.post(
        "/api/auth/register",
        json={"email": "student_a@memora.test", "password": "Password123!", "full_name": "Student A"},
    )
    assert r_reg_a.status_code == 201
    token_a = r_reg_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    r_reg_b = client.post(
        "/api/auth/register",
        json={"email": "student_b@memora.test", "password": "Password123!", "full_name": "Student B"},
    )
    assert r_reg_b.status_code == 201
    token_b = r_reg_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Forgot & Reset password flow on Student B
    r_forgot = client.post("/api/auth/forgot-password", json={"email": "student_b@memora.test"})
    assert r_forgot.status_code == 200
    reset_tok = r_forgot.json()["reset_token"]
    assert reset_tok
    r_reset = client.post(
        "/api/auth/reset-password",
        json={"token": reset_tok, "new_password": "NewPassword456!"},
    )
    assert r_reset.status_code == 200
    r_login_b = client.post(
        "/api/auth/login",
        json={"email": "student_b@memora.test", "password": "NewPassword456!"},
    )
    assert r_login_b.status_code == 200

    # 3. Onboarding for Student A
    r_onb = client.post(
        "/api/onboarding",
        headers=headers_a,
        json={
            "full_name": "Ananya Rao",
            "education_level": "Undergraduate",
            "course_branch": "Computer Science",
            "learning_goals": "Retain ML and Systems fundamentals",
            "subjects": [
                {"name": "Machine Learning", "color": "#6558E8"},
                {"name": "Databases", "color": "#16A37A"},
            ],
        },
    )
    assert r_onb.status_code == 200
    assert r_onb.json()["onboarding_completed"] is True

    subjects = client.get("/api/subjects", headers=headers_a).json()
    ml_subj_id = subjects[0]["id"]

    # 4. Upload PDF, DOCX, and PPTX and verify real extraction
    pdf_resp = client.post(
        "/api/materials/upload",
        headers=headers_a,
        files={"file": ("ml_notes.pdf", _create_sample_pdf_bytes(), "application/pdf")},
        data={"title": "ML Lecture PDF", "subject_id": str(ml_subj_id)},
    )
    assert pdf_resp.status_code == 200, pdf_resp.text
    pdf_mat = pdf_resp.json()
    assert pdf_mat["processing_status"] == "processed"
    assert len(pdf_mat["extracted_topics"]) >= 1

    docx_resp = client.post(
        "/api/materials/upload",
        headers=headers_a,
        files={
            "file": (
                "db_notes.docx",
                _create_sample_docx_bytes(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"title": "DB Lecture DOCX"},
    )
    assert docx_resp.status_code == 200, docx_resp.text
    assert len(docx_resp.json()["extracted_topics"]) >= 2

    pptx_resp = client.post(
        "/api/materials/upload",
        headers=headers_a,
        files={
            "file": (
                "os_slides.pptx",
                _create_sample_pptx_bytes(),
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            )
        },
        data={"title": "OS Slides PPTX"},
    )
    assert pptx_resp.status_code == 200, pptx_resp.text
    assert "Round Robin" in pptx_resp.json()["text_preview"]

    # CRITICAL REQUIREMENT: Before confirmation, topics must NOT appear in Student A's learning history
    assert len(client.get("/api/topics", headers=headers_a).json()) == 0

    # Confirm ONLY 1 selected topic from the PDF (not all extracted topics)
    first_extracted = pdf_mat["extracted_topics"][0]
    confirm_resp = client.post(
        f"/api/materials/{pdf_mat['id']}/confirm-topics",
        headers=headers_a,
        json={
            "topics": [
                {
                    "name": first_extracted["name"],
                    "description": first_extracted["description"],
                    "source_excerpt": first_extracted["source_excerpt"],
                    "subtopics": first_extracted["subtopics"],
                    "learning_date": "2026-12-10T12:00:00Z",
                    "subject_id": ml_subj_id,
                }
            ]
        },
    )
    assert confirm_resp.status_code == 200
    assert confirm_resp.json()["confirmed_count"] == 1
    topic_id = confirm_resp.json()["topics"][0]["id"]

    # Verify Student B cannot see Student A's topics (account isolation)
    assert len(client.get("/api/topics", headers=headers_b).json()) == 0
    assert client.get(f"/api/topics/{topic_id}", headers=headers_b).status_code == 404

    # Verify unassessed topic transparently reports collecting_learning_data
    t_detail = client.get(f"/api/topics/{topic_id}", headers=headers_a).json()
    assert t_detail["data_status"] == "collecting_learning_data"
    assert t_detail["current_retention"] is None

    # 5. Generate Baseline Assessment & Submit Answers
    gen_resp = client.post(
        "/api/assessments/generate",
        headers=headers_a,
        json={
            "topic_id": topic_id,
            "assessment_type": "baseline",
            "difficulty": "medium",
            "num_questions": 4,
        },
    )
    assert gen_resp.status_code == 200
    assess_data = gen_resp.json()
    assess_id = assess_data["assessment"]["id"]
    questions = assess_data["questions"]
    assert len(questions) >= 1

    answers_payload = [
        {
            "question_id": q["id"],
            "student_answer": q["options"][0] if q["options"] else "Gradient descent minimizes cost iteratively",
            "response_time_sec": 12.5,
        }
        for q in questions
    ]
    sub_resp = client.post(
        f"/api/assessments/{assess_id}/submit",
        headers=headers_a,
        json={"answers": answers_payload},
    )
    assert sub_resp.status_code == 200
    sub_json = sub_resp.json()
    assert sub_json["score_percent"] is not None
    assert sub_json["updated_prediction"]["estimated_retention"] is not None
    assert sub_json["updated_prediction"]["predicted_future_score"] is not None
    assert len(sub_json["updated_prediction"]["future_curve"]) == 7

    # Generate follow-up assessment and verify variation
    gen2 = client.post(
        "/api/assessments/generate",
        headers=headers_a,
        json={
            "topic_id": topic_id,
            "assessment_type": "adaptive_followup",
            "difficulty": "adaptive",
            "num_questions": 4,
        },
    )
    assert gen2.status_code == 200
    assert gen2.json()["assessment"]["id"] != assess_id

    # 6. Analytics & Revision Planner
    analytics = client.get("/api/analytics", headers=headers_a).json()
    assert analytics["total_topics"] == 1
    assert analytics["calibrated_topics"] == 1
    assert analytics["overall_retention"] is not None

    planner = client.get("/api/revisions", headers=headers_a).json()
    all_revs = planner["today_revisions"] + planner["upcoming_revisions"]
    assert len(all_revs) >= 1
    sched_id = all_revs[0]["id"]

    comp_rev = client.post(
        f"/api/revisions/{sched_id}/complete",
        headers=headers_a,
        json={"duration_minutes": 20, "notes": "Reviewed formulas"},
    )
    assert comp_rev.status_code == 200
    assert comp_rev.json()["next_schedule"] is not None

    # 7. Grounded AI Assistant
    chat_resp = client.post(
        "/api/assistant/query",
        headers=headers_a,
        json={
            "message": "Explain gradient descent from my study material",
            "topic_id": topic_id,
            "action": "chat",
        },
    )
    assert chat_resp.status_code == 200
    assert "content" in chat_resp.json()

    # 8. Demo Mode isolation check
    demo_resp = client.post("/api/auth/demo-login")
    assert demo_resp.status_code == 200
    assert demo_resp.json()["user"]["is_demo"] is True
    demo_headers = {"Authorization": f"Bearer {demo_resp.json()['access_token']}"}

    # 9. Advanced Research Upgrade verification
    # Add a second manual topic for Student A to test Concept Dependency Graph & Impact Analysis
    t2_resp = client.post(
        "/api/topics",
        headers=headers_a,
        json={
            "name": "Neural Network Backpropagation",
            "subject_id": ml_subj_id,
            "description": "Chain rule gradient backpropagation across deep layers",
            "source_excerpt": "Backpropagation applies the chain rule using gradient descent.",
            "subtopics": ["Chain Rule", "ReLU Activation"],
        },
    )
    assert t2_resp.status_code == 200
    topic2_id = t2_resp.json()["id"]

    dep_resp = client.post(
        "/api/research/dependencies",
        headers=headers_a,
        json={
            "prerequisite_topic_id": topic_id,
            "dependent_topic_id": topic2_id,
            "strength": 0.9,
            "rationale": "Gradient descent is foundational for backpropagation.",
        },
    )
    assert dep_resp.status_code == 200
    assert len(dep_resp.json()["edges"]) >= 1

    # Forgetting Risk & XAI
    risks_a = client.get("/api/research/risk-predictions", headers=headers_a).json()
    assert len(risks_a["topics"]) == 2
    t2_risk = next(x for x in risks_a["topics"] if x["topic_id"] == topic2_id)
    assert t2_risk["risk_level"] == "Insufficient Data"
    assert "explainable_ai" in t2_risk

    # What-If Simulator on calibrated topic_id
    for scen in ("wait_days", "revise_today", "practice_n_times", "best_topic_first"):
        sim_r = client.post(
            "/api/research/what-if",
            headers=headers_a,
            json={"topic_id": topic_id, "scenario": scen, "days_ahead": 7, "practice_count": 3},
        )
        assert sim_r.status_code == 200
        assert "disclaimer" in sim_r.json()

    # Chronological Model Comparison: honest insufficient_data for Student A (fewer than 4 pairs),
    # and full chronological evaluation for Demo account (which has >= 4 sequential pairs)
    mc_a = client.get("/api/research/model-comparison", headers=headers_a).json()
    assert mc_a["data_status"] == "insufficient_data"

    mc_demo = client.get("/api/research/model-comparison", headers=demo_headers).json()
    assert mc_demo["data_status"] == "evaluated"
    assert len(mc_demo["models"]) == 4

    # Revision Effectiveness Intelligence
    rev_intel = client.get("/api/research/revision-effectiveness", headers=demo_headers).json()
    assert "method_effectiveness" in rev_intel

    # Learning Experiment Mode: informed consent, observation recording, withdrawal
    exp_init = client.get("/api/research/experiment", headers=headers_a).json()
    assert exp_init["enrolled"] is False

    exp_join = client.post(
        "/api/research/experiment/consent",
        headers=headers_a,
        json={"consent_given": True, "preferred_arm": "adaptive"},
    )
    assert exp_join.status_code == 200
    assert exp_join.json()["enrolled"] is True
    assert exp_join.json()["anonymized_participant_id"].startswith("PART-")

    # Submitting gen2 assessment while enrolled logs an authentic observation
    qs2 = gen2.json()["questions"]
    sub2 = client.post(
        f"/api/assessments/{gen2.json()['assessment']['id']}/submit",
        headers=headers_a,
        json={
            "answers": [
                {
                    "question_id": q["id"],
                    "student_answer": q["options"][0] if q["options"] else "Gradient descent",
                    "response_time_sec": 11.0,
                }
                for q in qs2
            ]
        },
    )
    assert sub2.status_code == 200
    exp_after = client.get("/api/research/experiment", headers=headers_a).json()
    assert len(exp_after["observations"]) == 1

    exp_withdraw = client.post("/api/research/experiment/withdraw", headers=headers_a)
    assert exp_withdraw.status_code == 200
    assert exp_withdraw.json()["enrolled"] is False
