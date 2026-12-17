from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# --- Auth ---
class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(default="", max_length=150)


class LoginRequest(BaseModel):
    email: str
    password: str


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=6, max_length=128)


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    education_level: Optional[str] = None
    course_branch: Optional[str] = None
    learning_goals: Optional[str] = None
    theme_preference: Optional[str] = None


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    education_level: Optional[str] = None
    course_branch: Optional[str] = None
    learning_goals: Optional[str] = None
    onboarding_completed: bool
    theme_preference: str
    is_demo: bool
    created_at: datetime

    class Config:
        from_attributes = True


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- Onboarding & Subjects ---
class SubjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    color: str = "#6558E8"
    description: Optional[str] = None


class OnboardingRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=150)
    education_level: str = Field(..., min_length=1, max_length=100)
    course_branch: str = Field(..., min_length=1, max_length=150)
    learning_goals: str = Field(..., min_length=1)
    subjects: List[SubjectCreate] = Field(..., min_length=1)


# --- Materials & Topic Extraction ---
class NotesUploadRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=10)
    subject_id: Optional[int] = None


class ConfirmedTopicItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str = ""
    source_excerpt: str = ""
    subtopics: List[str] = []
    learning_date: datetime
    subject_id: Optional[int] = None


class ConfirmTopicsRequest(BaseModel):
    topics: List[ConfirmedTopicItem] = Field(..., min_length=1)


# --- Topics ---
class TopicCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    subject_id: Optional[int] = None
    study_material_id: Optional[int] = None
    description: str = ""
    source_excerpt: str = ""
    learning_date: Optional[datetime] = None
    subtopics: List[str] = []


class TopicUpdate(BaseModel):
    name: Optional[str] = None
    subject_id: Optional[int] = None
    description: Optional[str] = None
    source_excerpt: Optional[str] = None
    learning_date: Optional[datetime] = None
    status: Optional[str] = None


class SubtopicCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    content_summary: str = ""


class SubtopicUpdate(BaseModel):
    title: Optional[str] = None
    content_summary: Optional[str] = None
    is_completed: Optional[bool] = None


class LearningSessionCreate(BaseModel):
    session_type: str = "revision"
    revision_method: str = "active_recall"  # active_recall, quiz_practice, notes_review, flashcards
    duration_minutes: int = Field(default=25, ge=1, le=600)
    notes: Optional[str] = None
    completed: bool = True
    session_date: Optional[datetime] = None


# --- Assessments ---
class GenerateAssessmentRequest(BaseModel):
    topic_id: int
    assessment_type: str = "adaptive_followup"  # baseline, adaptive_followup, revision_check, practice
    difficulty: str = "adaptive"  # easy, medium, hard, adaptive
    num_questions: int = Field(default=5, ge=3, le=12)


class AnswerSubmissionItem(BaseModel):
    question_id: int
    student_answer: str
    response_time_sec: float = Field(default=15.0, ge=0.5, le=1800.0)


class SubmitAssessmentRequest(BaseModel):
    answers: List[AnswerSubmissionItem]


# --- Revisions ---
class CompleteRevisionRequest(BaseModel):
    duration_minutes: int = Field(default=20, ge=1, le=300)
    revision_method: str = "active_recall"
    notes: Optional[str] = None


# --- Assistant ---
class AssistantQueryRequest(BaseModel):
    message: str = Field(..., min_length=1)
    topic_id: Optional[int] = None
    action: str = "chat"  # chat, explain, summarize, practice_questions, flashcards, weak_topics, revision_reason


# --- Research Upgrade ---
class DependencyCreateRequest(BaseModel):
    prerequisite_topic_id: int
    dependent_topic_id: int
    strength: float = Field(default=0.8, ge=0.1, le=1.0)
    rationale: str = ""


class WhatIfSimulationRequest(BaseModel):
    topic_id: int
    scenario: str  # wait_days | revise_today | practice_n_times | best_topic_first
    days_ahead: int = Field(default=7, ge=1, le=60)
    practice_count: int = Field(default=3, ge=1, le=10)


class ExperimentConsentRequest(BaseModel):
    consent_given: bool
    preferred_arm: Optional[str] = None  # adaptive | fixed (random/balanced if omitted)
