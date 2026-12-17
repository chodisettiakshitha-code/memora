import React, { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Loader2,
  Play,
  Sparkles,
  XCircle,
} from "lucide-react";
import { apiRequest } from "../api/client";
import { AppLayout } from "../components/Layout";
import { EmptyState, PageHeader, RetentionBadge } from "../components/UI";
import { AssessmentSummary, QuestionItem, TopicItem } from "../types";

export const AssessmentsPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialTopicId = searchParams.get("topicId") || "";

  const [topics, setTopics] = useState<TopicItem[]>([]);
  const [history, setHistory] = useState<AssessmentSummary[]>([]);
  const [selectedTopicId, setSelectedTopicId] = useState<string>(initialTopicId);
  const [assessType, setAssessType] = useState("adaptive_followup");
  const [difficulty, setDifficulty] = useState("adaptive");
  const [numQuestions, setNumQuestions] = useState(5);
  const [generating, setGenerating] = useState(false);

  // Active quiz state
  const [activeAssessment, setActiveAssessment] = useState<AssessmentSummary | null>(null);
  const [questions, setQuestions] = useState<QuestionItem[]>([]);
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [timeSpent, setTimeSpent] = useState<Record<number, number>>({});
  const questionStartRef = useRef<Record<number, number>>({});
  const [submitting, setSubmitting] = useState(false);
  const [submissionResult, setSubmissionResult] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = async () => {
    const [tData, hData] = await Promise.all([
      apiRequest<TopicItem[]>("/api/topics"),
      apiRequest<AssessmentSummary[]>("/api/assessments"),
    ]);
    setTopics(tData);
    setHistory(hData);
    if (!selectedTopicId && tData.length > 0) {
      setSelectedTopicId(String(tData[0].id));
    }
  };

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTopicId) return;
    setError(null);
    setSubmissionResult(null);
    setGenerating(true);
    try {
      const res = await apiRequest<{ assessment: AssessmentSummary; questions: QuestionItem[] }>(
        "/api/assessments/generate",
        {
          method: "POST",
          body: JSON.stringify({
            topic_id: Number(selectedTopicId),
            assessment_type: assessType,
            difficulty,
            num_questions: numQuestions,
          }),
        }
      );
      setActiveAssessment(res.assessment);
      setQuestions(res.questions);
      setAnswers({});
      const now = Date.now();
      const starts: Record<number, number> = {};
      res.questions.forEach((q) => {
        starts[q.id] = now;
      });
      questionStartRef.current = starts;
      setTimeSpent({});
    } catch (err: any) {
      setError(err.message || "Failed to generate assessment");
    } finally {
      setGenerating(false);
    }
  };

  const handleAnswerChange = (qId: number, value: string) => {
    setAnswers((prev) => ({ ...prev, [qId]: value }));
    const start = questionStartRef.current[qId] || Date.now();
    const secs = Math.max(1.5, Math.round((Date.now() - start) / 100) / 10);
    setTimeSpent((prev) => ({ ...prev, [qId]: secs }));
  };

  const handleSubmitAssessment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeAssessment) return;
    setSubmitting(true);
    setError(null);
    try {
      const payload = {
        answers: questions.map((q) => ({
          question_id: q.id,
          student_answer: answers[q.id] || "",
          response_time_sec: timeSpent[q.id] || 15.0,
        })),
      };
      const res = await apiRequest(`/api/assessments/${activeAssessment.id}/submit`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setSubmissionResult(res);
      setActiveAssessment(null);
      await loadAll();
    } catch (err: any) {
      setError(err.message || "Failed to submit assessment");
    } finally {
      setSubmitting(false);
    }
  };

  const viewPastAssessment = async (id: number) => {
    const res = await apiRequest<{ assessment: AssessmentSummary; questions: QuestionItem[] }>(
      `/api/assessments/${id}`
    );
    setActiveAssessment(null);
    setSubmissionResult({
      assessment_id: res.assessment.id,
      score_percent: res.assessment.score_percent,
      correct_count: res.assessment.correct_count,
      total_questions: res.assessment.total_questions,
      avg_response_time_sec: res.assessment.avg_response_time_sec,
      results: res.questions.map((q) => ({
        question_id: q.id,
        prompt: q.prompt,
        question_type: q.question_type,
        student_answer: q.student_answer,
        correct_answer: q.correct_answer,
        is_correct: q.is_correct,
        feedback: q.feedback,
        explanation: q.explanation,
        source_reference: q.source_reference,
      })),
    });
  };

  return (
    <AppLayout>
      <PageHeader
        title="Assessment Center"
        subtitle="Material-grounded baseline and adaptive follow-up quizzes that calibrate your retention model."
      />

      {error ? (
        <div className="mb-4 rounded-xl border border-[#E35D6A]/30 bg-[#E35D6A]/10 px-4 py-3 text-xs font-medium text-[#E35D6A]">
          {error}
        </div>
      ) : null}

      {/* Generator Bar */}
      {topics.length === 0 ? (
        <EmptyState
          icon={<ClipboardCheck className="h-6 w-6" />}
          title="No confirmed topics available"
          description="Confirm topics from an uploaded study material or add a topic in My Learning before generating assessments."
        />
      ) : (
        <div className="space-y-6">
          <form onSubmit={handleGenerate} className="memora-card grid gap-3 p-5 md:grid-cols-5 md:items-end">
            <div className="md:col-span-2">
              <label className="mb-1 block text-xs font-medium">Topic</label>
              <select
                value={selectedTopicId}
                onChange={(e) => setSelectedTopicId(e.target.value)}
                className="memora-input"
              >
                {topics.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} ({t.subject_name})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Assessment Type</label>
              <select
                value={assessType}
                onChange={(e) => setAssessType(e.target.value)}
                className="memora-input"
              >
                <option value="baseline">Baseline Check</option>
                <option value="adaptive_followup">Adaptive Follow-up</option>
                <option value="revision_check">Revision Check</option>
                <option value="practice">Practice Quiz</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Difficulty &amp; Count</label>
              <div className="flex gap-2">
                <select
                  value={difficulty}
                  onChange={(e) => setDifficulty(e.target.value)}
                  className="memora-input"
                >
                  <option value="adaptive">Adaptive</option>
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                </select>
                <select
                  value={numQuestions}
                  onChange={(e) => setNumQuestions(Number(e.target.value))}
                  className="memora-input w-20"
                >
                  <option value={3}>3 Qs</option>
                  <option value={5}>5 Qs</option>
                  <option value={8}>8 Qs</option>
                </select>
              </div>
            </div>
            <button type="submit" disabled={generating} className="memora-btn-primary h-[42px]">
              {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
              {generating ? "Generating..." : "Start Quiz"}
            </button>
          </form>

          {/* Active Quiz Runner */}
          {activeAssessment ? (
            <form onSubmit={handleSubmitAssessment} className="memora-card border-[#6558E8]/40 p-6 shadow-elevated">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4 dark:border-slate-800">
                <div>
                  <h2 className="text-lg font-semibold">{activeAssessment.topic_name}</h2>
                  <p className="text-xs text-slate-500">
                    Type: {activeAssessment.assessment_type.replace("_", " ")} · Difficulty: {activeAssessment.difficulty} · Generator: {activeAssessment.generation_mode}
                  </p>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full bg-[#6558E8]/10 px-3 py-1 text-xs font-medium text-[#6558E8]">
                  <Clock className="h-3.5 w-3.5" /> {questions.length} Grounded Questions
                </span>
              </div>

              <div className="space-y-6">
                {questions.map((q, idx) => (
                  <div key={q.id} className="rounded-xl border border-slate-200/80 p-4 dark:border-slate-800">
                    <div className="mb-2 flex items-center justify-between text-xs">
                      <span className="font-semibold text-[#6558E8]">
                        Question {idx + 1} · {q.question_type.replace("_", " ").toUpperCase()}
                      </span>
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] capitalize text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        {q.difficulty} · {q.concept_tag}
                      </span>
                    </div>
                    <p className="whitespace-pre-wrap text-sm font-medium text-slate-900 dark:text-slate-100">
                      {q.prompt}
                    </p>

                    {q.options && q.options.length > 0 ? (
                      <div className="mt-3 grid gap-2 sm:grid-cols-2">
                        {q.options.map((opt) => {
                          const selected = answers[q.id] === opt;
                          return (
                            <button
                              key={opt}
                              type="button"
                              onClick={() => handleAnswerChange(q.id, opt)}
                              className={`rounded-xl border px-3.5 py-2.5 text-left text-xs font-medium transition ${
                                selected
                                  ? "border-[#6558E8] bg-[#6558E8]/10 text-[#6558E8] dark:text-[#8B9CF6]"
                                  : "border-slate-200 hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                              }`}
                            >
                              {opt}
                            </button>
                          );
                        })}
                      </div>
                    ) : (
                      <textarea
                        rows={q.question_type === "short_answer" ? 2 : 3}
                        value={answers[q.id] || ""}
                        onChange={(e) => handleAnswerChange(q.id, e.target.value)}
                        placeholder={
                          q.question_type === "coding"
                            ? "Write your code or pseudocode here..."
                            : "Type your answer grounded in the study material..."
                        }
                        className="memora-input mt-3"
                      />
                    )}
                  </div>
                ))}
              </div>

              <div className="mt-6 flex justify-end">
                <button type="submit" disabled={submitting} className="memora-btn-primary px-6 py-2.5">
                  {submitting ? "Evaluating & Updating ML Model..." : "Submit Assessment"}
                </button>
              </div>
            </form>
          ) : null}

          {/* Instant Feedback & Updated ML Prediction */}
          {submissionResult ? (
            <div className="memora-card p-6 shadow-elevated">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 pb-4 dark:border-slate-800">
                <div>
                  <h2 className="text-lg font-semibold">Assessment Feedback &amp; Model Update</h2>
                  <p className="text-xs text-slate-500">
                    Score: <strong className="text-slate-900 dark:text-white">{submissionResult.score_percent}%</strong> ({submissionResult.correct_count}/{submissionResult.total_questions} correct) · Avg Response Time: {submissionResult.avg_response_time_sec}s
                  </p>
                </div>
                {submissionResult.updated_prediction ? (
                  <div className="flex items-center gap-2">
                    <RetentionBadge
                      retention={submissionResult.updated_prediction.estimated_retention}
                      dataStatus={submissionResult.updated_prediction.data_status}
                      uncertainty={submissionResult.updated_prediction.uncertainty}
                    />
                    <span className="inline-flex items-center gap-1 rounded-full bg-[#6558E8]/10 px-2.5 py-1 text-xs font-medium text-[#6558E8]">
                      <Sparkles className="h-3 w-3" /> Schedule Updated
                    </span>
                  </div>
                ) : null}
              </div>

              <div className="space-y-4">
                {submissionResult.results?.map((r: any, idx: number) => (
                  <div
                    key={r.question_id || idx}
                    className={`rounded-xl border p-4 text-xs ${
                      r.is_correct
                        ? "border-[#16A37A]/30 bg-[#16A37A]/5"
                        : "border-[#E35D6A]/30 bg-[#E35D6A]/5"
                    }`}
                  >
                    <div className="flex items-start gap-2.5">
                      {r.is_correct ? (
                        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#16A37A]" />
                      ) : (
                        <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E35D6A]" />
                      )}
                      <div className="space-y-1.5">
                        <p className="text-sm font-medium text-slate-900 dark:text-slate-100">{r.prompt}</p>
                        <p>
                          <span className="font-semibold">Your answer:</span> {r.student_answer || "(blank)"}
                        </p>
                        {!r.is_correct ? (
                          <p className="text-[#16A37A]">
                            <span className="font-semibold">Expected answer:</span> {r.correct_answer}
                          </p>
                        ) : null}
                        <p className="text-slate-600 dark:text-slate-300">{r.feedback}</p>
                        {r.source_reference ? (
                          <p className="italic text-slate-400">Source: &ldquo;{r.source_reference}&rdquo;</p>
                        ) : null}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}

          {/* Assessment History */}
          <div className="memora-card p-6">
            <h2 className="mb-4 text-base font-semibold">Assessment History</h2>
            {history.length === 0 ? (
              <p className="text-xs text-slate-500">No assessments recorded yet. Generate your first baseline quiz above.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                    <tr>
                      <th className="pb-2.5 font-medium">Topic</th>
                      <th className="pb-2.5 font-medium">Type</th>
                      <th className="pb-2.5 font-medium">Difficulty</th>
                      <th className="pb-2.5 font-medium">Score</th>
                      <th className="pb-2.5 font-medium">Avg Time</th>
                      <th className="pb-2.5 font-medium">Date</th>
                      <th className="pb-2.5 font-medium text-right">Review</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {history.map((a) => (
                      <tr key={a.id}>
                        <td className="py-3 font-medium text-slate-900 dark:text-slate-100">{a.topic_name}</td>
                        <td className="py-3 capitalize text-slate-500">{a.assessment_type.replace("_", " ")}</td>
                        <td className="py-3 capitalize text-slate-500">{a.difficulty}</td>
                        <td className="py-3 font-semibold text-[#6558E8]">
                          {a.score_percent !== null && a.score_percent !== undefined ? `${a.score_percent}%` : "In Progress"}
                        </td>
                        <td className="py-3 text-slate-500">{a.avg_response_time_sec ? `${a.avg_response_time_sec}s` : "—"}</td>
                        <td className="py-3 text-slate-500">{new Date(a.created_at).toLocaleDateString()}</td>
                        <td className="py-3 text-right">
                          <button
                            onClick={() => viewPastAssessment(a.id)}
                            className="font-medium text-[#6558E8] hover:underline"
                          >
                            View Feedback
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </AppLayout>
  );
};
