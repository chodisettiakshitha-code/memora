from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(150), nullable=False, default="")
    education_level = Column(String(100), nullable=True)
    course_branch = Column(String(150), nullable=True)
    learning_goals = Column(Text, nullable=True)
    onboarding_completed = Column(Boolean, default=False, nullable=False)
    theme_preference = Column(String(20), default="light", nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    subjects = relationship("Subject", back_populates="user", cascade="all, delete-orphan")
    materials = relationship("StudyMaterial", back_populates="user", cascade="all, delete-orphan")
    topics = relationship("Topic", back_populates="user", cascade="all, delete-orphan")
    assessments = relationship("Assessment", back_populates="user", cascade="all, delete-orphan")
    retention_records = relationship("RetentionRecord", back_populates="user", cascade="all, delete-orphan")
    revision_schedules = relationship("RevisionSchedule", back_populates="user", cascade="all, delete-orphan")
    recommendations = relationship("AIRecommendation", back_populates="user", cascade="all, delete-orphan")


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token = Column(String(128), unique=True, index=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Subject(Base):
    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    color = Column(String(30), default="#6558E8", nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="subjects")
    topics = relationship("Topic", back_populates="subject")
    materials = relationship("StudyMaterial", back_populates="subject")


class StudyMaterial(Base):
    __tablename__ = "study_materials"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_type = Column(String(30), nullable=False)  # pdf, pptx, ppt, docx, txt, notes
    file_path = Column(String(500), nullable=True)
    file_size = Column(Integer, default=0, nullable=False)
    raw_text = Column(Text, nullable=False, default="")
    extracted_structure_json = Column(Text, nullable=False, default="[]")
    processing_status = Column(String(40), default="pending", nullable=False)  # pending, processed, confirmed, failed
    error_message = Column(Text, nullable=True)
    uploaded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="materials")
    subject = relationship("Subject", back_populates="materials")
    topics = relationship("Topic", back_populates="study_material")


class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    study_material_id = Column(Integer, ForeignKey("study_materials.id", ondelete="SET NULL"), nullable=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=False, default="")
    source_excerpt = Column(Text, nullable=False, default="")
    learning_date = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    is_confirmed = Column(Boolean, default=True, nullable=False)
    status = Column(String(40), default="active", nullable=False)  # active, needs_revision, mastered, paused

    initial_score = Column(Float, nullable=True)
    latest_score = Column(Float, nullable=True)
    current_retention = Column(Float, nullable=True)
    predicted_future_retention = Column(Float, nullable=True)
    retention_confidence = Column(Float, nullable=True)
    retention_uncertainty = Column(Float, nullable=True)
    forgetting_rate = Column(Float, nullable=True)
    bkt_mastery = Column(Float, nullable=True)
    data_status = Column(String(50), default="collecting_learning_data", nullable=False)
    last_revised_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="topics")
    subject = relationship("Subject", back_populates="topics")
    study_material = relationship("StudyMaterial", back_populates="topics")
    subtopics = relationship("Subtopic", back_populates="topic", cascade="all, delete-orphan")
    sessions = relationship("LearningSession", back_populates="topic", cascade="all, delete-orphan")
    assessments = relationship("Assessment", back_populates="topic", cascade="all, delete-orphan")
    retention_records = relationship("RetentionRecord", back_populates="topic", cascade="all, delete-orphan")
    revision_schedules = relationship("RevisionSchedule", back_populates="topic", cascade="all, delete-orphan")


class Subtopic(Base):
    __tablename__ = "subtopics"

    id = Column(Integer, primary_key=True, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    content_summary = Column(Text, nullable=False, default="")
    is_completed = Column(Boolean, default=False, nullable=False)
    order_index = Column(Integer, default=0, nullable=False)

    topic = relationship("Topic", back_populates="subtopics")


class LearningSession(Base):
    __tablename__ = "learning_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    session_type = Column(String(40), default="initial_study", nullable=False)  # initial_study, revision, practice
    revision_method = Column(String(40), default="active_recall", nullable=False)  # active_recall, quiz_practice, notes_review, flashcards
    duration_minutes = Column(Integer, default=30, nullable=False)
    notes = Column(Text, nullable=True)
    completed = Column(Boolean, default=True, nullable=False)
    session_date = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    topic = relationship("Topic", back_populates="sessions")


class Assessment(Base):
    __tablename__ = "assessments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    assessment_type = Column(String(40), default="baseline", nullable=False)  # baseline, adaptive_followup, revision_check, practice
    difficulty = Column(String(30), default="medium", nullable=False)  # easy, medium, hard, adaptive
    generation_mode = Column(String(50), default="local_grounded_nlp", nullable=False)
    total_questions = Column(Integer, default=0, nullable=False)
    correct_count = Column(Integer, default=0, nullable=False)
    score_percent = Column(Float, nullable=True)
    avg_response_time_sec = Column(Float, nullable=True)
    status = Column(String(30), default="in_progress", nullable=False)  # in_progress, completed
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="assessments")
    topic = relationship("Topic", back_populates="assessments")
    questions = relationship("Question", back_populates="assessment", cascade="all, delete-orphan")
    answers = relationship("StudentAnswer", back_populates="assessment", cascade="all, delete-orphan")


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    question_type = Column(String(30), nullable=False)  # mcq, true_false, short_answer, conceptual, coding
    difficulty = Column(String(20), default="medium", nullable=False)
    prompt = Column(Text, nullable=False)
    options_json = Column(Text, nullable=True)
    correct_answer = Column(Text, nullable=False)
    explanation = Column(Text, nullable=False, default="")
    source_reference = Column(Text, nullable=False, default="")
    concept_tag = Column(String(120), nullable=False, default="")
    variation_seed = Column(String(80), nullable=False, default="")
    order_index = Column(Integer, default=0, nullable=False)

    assessment = relationship("Assessment", back_populates="questions")
    answers = relationship("StudentAnswer", back_populates="question", cascade="all, delete-orphan")


class StudentAnswer(Base):
    __tablename__ = "student_answers"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    student_answer = Column(Text, nullable=False, default="")
    is_correct = Column(Boolean, default=False, nullable=False)
    score_fraction = Column(Float, default=0.0, nullable=False)
    feedback = Column(Text, nullable=False, default="")
    response_time_sec = Column(Float, default=15.0, nullable=False)
    answered_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    assessment = relationship("Assessment", back_populates="answers")
    question = relationship("Question", back_populates="answers")


class RetentionRecord(Base):
    __tablename__ = "retention_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    recorded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    estimated_retention = Column(Float, nullable=False)
    predicted_next_score = Column(Float, nullable=False)
    confidence = Column(Float, nullable=False)
    uncertainty = Column(Float, nullable=False)
    model_used = Column(String(60), nullable=False)
    bkt_mastery = Column(Float, nullable=False)
    forgetting_rate = Column(Float, nullable=False)
    days_since_learning = Column(Float, default=0.0, nullable=False)
    days_since_revision = Column(Float, default=0.0, nullable=False)
    factors_json = Column(Text, nullable=False, default="{}")

    user = relationship("User", back_populates="retention_records")
    topic = relationship("Topic", back_populates="retention_records")


class RevisionSchedule(Base):
    __tablename__ = "revision_schedules"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    recommended_date = Column(DateTime(timezone=True), nullable=False)
    priority = Column(String(20), default="medium", nullable=False)  # critical, high, medium, low
    priority_score = Column(Float, default=50.0, nullable=False)
    reason = Column(Text, nullable=False, default="")
    practice_questions_json = Column(Text, nullable=False, default="[]")
    status = Column(String(20), default="upcoming", nullable=False)  # due, upcoming, completed, skipped
    completed_at = Column(DateTime(timezone=True), nullable=True)
    reassessment_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="revision_schedules")
    topic = relationship("Topic", back_populates="revision_schedules")


class AIRecommendation(Base):
    __tablename__ = "ai_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=True, index=True)
    recommendation_type = Column(String(40), nullable=False)  # revision_alert, weak_topic, decay_warning, mastery_milestone
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    metadata_json = Column(Text, nullable=False, default="{}")
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="recommendations")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True)
    role = Column(String(20), nullable=False)  # user, assistant
    content = Column(Text, nullable=False)
    citations_json = Column(Text, nullable=False, default="[]")
    is_external_explanation = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ConceptDependency(Base):
    __tablename__ = "concept_dependencies"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    prerequisite_topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    dependent_topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    strength = Column(Float, default=0.8, nullable=False)
    rationale = Column(Text, nullable=False, default="")
    is_auto_inferred = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ExperimentEnrollment(Base):
    __tablename__ = "experiment_enrollments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    consent_given = Column(Boolean, default=False, nullable=False)
    consent_timestamp = Column(DateTime(timezone=True), nullable=True)
    anonymized_participant_id = Column(String(64), unique=True, nullable=False)
    assigned_arm = Column(String(30), default="adaptive", nullable=False)  # adaptive | fixed
    study_protocol = Column(String(80), default="Adaptive vs Fixed Spaced Recall v1", nullable=False)
    withdrawn = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ExperimentObservation(Base):
    __tablename__ = "experiment_observations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    enrollment_id = Column(Integer, ForeignKey("experiment_enrollments.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    arm = Column(String(30), nullable=False)  # adaptive | fixed
    revision_method = Column(String(40), default="active_recall", nullable=False)
    pre_score = Column(Float, nullable=True)
    post_score = Column(Float, nullable=True)
    delayed_score = Column(Float, nullable=True)
    interval_days = Column(Float, default=0.0, nullable=False)
    recorded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
