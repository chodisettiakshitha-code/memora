export interface User {
  id: number;
  email: string;
  full_name: string;
  education_level?: string | null;
  course_branch?: string | null;
  learning_goals?: string | null;
  onboarding_completed: boolean;
  theme_preference: "light" | "dark" | string;
  is_demo: boolean;
  created_at: string;
}

export interface Subject {
  id: number;
  name: string;
  color: string;
  description?: string | null;
  topic_count: number;
}

export interface Subtopic {
  id: number;
  title: string;
  content_summary: string;
  is_completed: boolean;
}

export interface TopicItem {
  id: number;
  name: string;
  subject_id?: number | null;
  subject_name: string;
  subject_color: string;
  study_material_id?: number | null;
  study_material_title?: string | null;
  description: string;
  learning_date: string;
  status: string;
  initial_score?: number | null;
  latest_score?: number | null;
  current_retention?: number | null;
  predicted_future_retention?: number | null;
  retention_confidence?: number | null;
  retention_uncertainty?: number | null;
  forgetting_rate?: number | null;
  bkt_mastery?: number | null;
  data_status: string;
  last_revised_at?: string | null;
  assessments_count: number;
  revisions_count: number;
  subtopics: Subtopic[];
  created_at: string;
}

export interface ExtractedTopicCandidate {
  temp_id: string;
  name: string;
  chapter_or_source: string;
  description: string;
  subtopics: string[];
  source_excerpt: string;
  word_count: number;
}

export interface StudyMaterial {
  id: number;
  title: string;
  file_name: string;
  file_type: string;
  file_size: number;
  subject_id?: number | null;
  subject_name?: string | null;
  processing_status: string;
  error_message?: string | null;
  extracted_topics: ExtractedTopicCandidate[];
  selected_topics: { id: number; name: string; learning_date: string }[];
  text_preview: string;
  uploaded_at: string;
}

export interface QuestionItem {
  id: number;
  question_type: "mcq" | "true_false" | "short_answer" | "conceptual" | "coding" | string;
  difficulty: string;
  prompt: string;
  options: string[];
  concept_tag: string;
  correct_answer?: string;
  explanation?: string;
  source_reference?: string;
  student_answer?: string;
  is_correct?: boolean;
  score_fraction?: number;
  feedback?: string;
}

export interface AssessmentSummary {
  id: number;
  topic_id: number;
  topic_name: string;
  subject_name?: string;
  assessment_type: string;
  difficulty: string;
  generation_mode: string;
  total_questions: number;
  correct_count?: number;
  score_percent?: number | null;
  avg_response_time_sec?: number | null;
  status: string;
  created_at: string;
  completed_at?: string | null;
}

export interface RevisionTask {
  id: number;
  topic_id: number;
  topic_name: string;
  subject_name: string;
  subject_color: string;
  current_retention?: number | null;
  predicted_future_retention?: number | null;
  data_status: string;
  recommended_date: string;
  priority: "critical" | "high" | "medium" | "low";
  priority_score: number;
  reason: string;
  practice_questions: {
    prompt: string;
    question_type: string;
    correct_answer: string;
    explanation: string;
  }[];
  status: string;
  completed_at?: string | null;
}
