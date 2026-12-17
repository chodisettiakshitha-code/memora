import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  BookOpen,
  BrainCircuit,
  CalendarClock,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Sparkles,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../api/client";
import { AppLayout } from "../components/Layout";
import { ConfidenceMeter, RetentionBadge, RetentionGauge } from "../components/UI";

export const TopicDetailsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [topic, setTopic] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const loadTopic = () => {
    setLoading(true);
    apiRequest(`/api/topics/${id}`)
      .then(setTopic)
      .catch(() => setTopic(null))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadTopic();
  }, [id]);

  const toggleSubtopic = async (stId: number, current: boolean) => {
    await apiRequest(`/api/topics/${id}/subtopics/${stId}`, {
      method: "PUT",
      body: JSON.stringify({ is_completed: !current }),
    });
    loadTopic();
  };

  if (loading) {
    return (
      <AppLayout>
        <div className="memora-card h-64 animate-pulse bg-slate-100/70 dark:bg-slate-800/40" />
      </AppLayout>
    );
  }

  if (!topic) {
    return (
      <AppLayout>
        <div className="memora-card p-8 text-center">
          <p className="text-sm text-slate-500">Topic not found.</p>
          <Link to="/learning" className="memora-btn-primary mt-4">Back to My Learning</Link>
        </div>
      </AppLayout>
    );
  }

  const pred = topic.prediction_details;
  const futureCurve = pred?.future_curve || [];
  const nextRevision = topic.revision_history?.find((r: any) => r.status !== "completed");

  return (
    <AppLayout>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <button
            onClick={() => navigate(-1)}
            className="rounded-xl border border-slate-200 p-2 text-slate-500 hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
          >
            <ArrowLeft className="h-4 w-4" />
          </button>
          <div>
            <div className="flex items-center gap-2">
              <span
                className="rounded-md px-2 py-0.5 text-[11px] font-semibold"
                style={{ backgroundColor: `${topic.subject_color}18`, color: topic.subject_color }}
              >
                {topic.subject_name}
              </span>
              <RetentionBadge
                retention={topic.current_retention}
                dataStatus={topic.data_status}
                uncertainty={topic.retention_uncertainty}
              />
            </div>
            <h1 className="mt-1 text-2xl font-bold tracking-tight">{topic.name}</h1>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <Link to={`/assistant?topicId=${topic.id}`} className="memora-btn-secondary">
            <Sparkles className="h-4 w-4 text-[#6558E8]" /> Ask AI Assistant
          </Link>
          <Link to={`/assessments?topicId=${topic.id}`} className="memora-btn-primary">
            <ClipboardCheck className="h-4 w-4" />
            {topic.assessments_count === 0 ? "Take Baseline Assessment" : "Take Reassessment"}
          </Link>
        </div>
      </div>

      {/* Metrics Summary Strip */}
      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="memora-card p-4">
          <p className="text-xs text-slate-500">Initial Assessment</p>
          <p className="mt-1 text-xl font-bold">
            {topic.initial_score !== null && topic.initial_score !== undefined ? `${topic.initial_score}%` : "Pending"}
          </p>
        </div>
        <div className="memora-card p-4">
          <p className="text-xs text-slate-500">Latest Assessment</p>
          <p className="mt-1 text-xl font-bold">
            {topic.latest_score !== null && topic.latest_score !== undefined ? `${topic.latest_score}%` : "Pending"}
          </p>
        </div>
        <div className="memora-card p-4">
          <p className="text-xs text-slate-500">5-Day Predicted Score</p>
          <p className="mt-1 text-xl font-bold text-[#6558E8]">
            {topic.predicted_future_retention !== null && topic.predicted_future_retention !== undefined
              ? `~${topic.predicted_future_retention}%`
              : "Collecting data"}
          </p>
          <p className="text-[11px] text-slate-400">
            Confidence: {topic.retention_confidence ? `${Math.round(topic.retention_confidence * 100)}%` : "Low"}
          </p>
        </div>
        <div className="memora-card p-4">
          <p className="text-xs text-slate-500">BKT Concept Mastery</p>
          <p className="mt-1 text-xl font-bold text-[#16A37A]">
            {topic.bkt_mastery !== null && topic.bkt_mastery !== undefined ? `${topic.bkt_mastery}%` : "35% prior"}
          </p>
          <p className="text-[11px] text-slate-400">
            Decay rate: {topic.forgetting_rate ?? "—"} / day
          </p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left 8 cols */}
        <div className="space-y-6 lg:col-span-8">
          {/* Predicted Future Retention Curve */}
          <div className="memora-card p-6">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold">Predicted 14-Day Knowledge Decay Curve</h2>
                <p className="text-xs text-slate-500">
                  {pred?.status_label} (Model: {pred?.model_used})
                </p>
              </div>
              <BrainCircuit className="h-5 w-5 text-[#6558E8]" />
            </div>

            {futureCurve.length === 0 ? (
              <div className="flex h-56 flex-col items-center justify-center rounded-xl bg-slate-50/80 p-4 text-center dark:bg-slate-800/40">
                <p className="text-sm font-medium">Collecting learning data</p>
                <p className="mt-1 text-xs text-slate-500">
                  Complete a baseline assessment for this topic so our ML engine can calibrate your personal decay curve.
                </p>
                <Link to={`/assessments?topicId=${topic.id}`} className="memora-btn-primary mt-3 text-xs">
                  Start Baseline Assessment
                </Link>
              </div>
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={futureCurve}>
                    <defs>
                      <linearGradient id="futRet" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#6558E8" stopOpacity={0.25} />
                        <stop offset="95%" stopColor="#6558E8" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" opacity={0.5} />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Area
                      type="monotone"
                      dataKey="upper_bound"
                      name="Upper Bound %"
                      stroke="#8B9CF6"
                      strokeDasharray="3 3"
                      fill="none"
                    />
                    <Area
                      type="monotone"
                      dataKey="predicted_retention"
                      name="Predicted Retention %"
                      stroke="#6558E8"
                      strokeWidth={2.5}
                      fill="url(#futRet)"
                    />
                    <Area
                      type="monotone"
                      dataKey="lower_bound"
                      name="Lower Bound %"
                      stroke="#E35D6A"
                      strokeDasharray="3 3"
                      fill="none"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Original Study Material & Subtopics */}
          <div className="memora-card p-6">
            <h2 className="mb-3 flex items-center gap-2 text-base font-semibold">
              <BookOpen className="h-4 w-4 text-[#6558E8]" /> Study Material &amp; Subtopics
            </h2>
            <p className="text-sm text-slate-600 dark:text-slate-300">{topic.description}</p>

            {topic.subtopics?.length > 0 ? (
              <div className="mt-4 space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Subtopics</p>
                {topic.subtopics.map((st: any) => (
                  <button
                    key={st.id}
                    type="button"
                    onClick={() => toggleSubtopic(st.id, st.is_completed)}
                    className="flex w-full items-center gap-2.5 rounded-xl border border-slate-100 px-3 py-2 text-left text-xs transition hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/50"
                  >
                    <CheckCircle2
                      className={`h-4 w-4 shrink-0 ${st.is_completed ? "text-[#16A37A]" : "text-slate-300"}`}
                    />
                    <span className={st.is_completed ? "line-through opacity-70" : "font-medium"}>
                      {st.title}
                    </span>
                  </button>
                ))}
              </div>
            ) : null}

            <div className="mt-5">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                Original Study Material Excerpt {topic.study_material_title ? `(${topic.study_material_title})` : ""}
              </p>
              <div className="max-h-64 overflow-y-auto whitespace-pre-wrap rounded-xl border border-slate-100 bg-slate-50/80 p-4 text-xs leading-relaxed text-slate-700 dark:border-slate-800 dark:bg-slate-800/40 dark:text-slate-300">
                {topic.source_excerpt || topic.material_full_text || "No source material excerpt attached."}
              </div>
            </div>
          </div>

          {/* Assessment & Retention History */}
          <div className="memora-card p-6">
            <h2 className="mb-4 text-base font-semibold">Assessment History</h2>
            {topic.assessments?.length === 0 ? (
              <p className="text-xs text-slate-500">No assessments taken for this topic yet.</p>
            ) : (
              <div className="space-y-2.5">
                {topic.assessments.map((a: any) => (
                  <div
                    key={a.id}
                    className="flex items-center justify-between rounded-xl border border-slate-100 p-3 text-xs dark:border-slate-800"
                  >
                    <div>
                      <p className="font-semibold capitalize">{a.assessment_type.replace("_", " ")} ({a.difficulty})</p>
                      <p className="text-slate-500">{new Date(a.created_at).toLocaleString()}</p>
                    </div>
                    <div className="text-right">
                      <p className="text-sm font-bold text-[#6558E8]">
                        {a.score_percent !== null ? `${a.score_percent}%` : "In Progress"}
                      </p>
                      <p className="text-slate-500">
                        {a.correct_count}/{a.total_questions} correct
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

          {/* Right 4 cols: Next Action, Forgetting Risk XAI, Dependency Impact, Related Concepts, Timeline */}
        <div className="space-y-6 lg:col-span-4">
          {topic.forgetting_risk ? (
            <div className="memora-card p-5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-semibold">Forgetting Risk &amp; XAI</h3>
                <span className="rounded-full bg-[#6558E8]/10 px-2.5 py-0.5 text-[11px] font-semibold text-[#6558E8]">
                  {topic.forgetting_risk.risk_level}
                </span>
              </div>
              <div className="flex items-center gap-3 rounded-xl bg-slate-50/80 p-3 dark:bg-slate-800/40">
                <RetentionGauge value={topic.current_retention} size={48} />
                <div className="min-w-0 flex-1">
                  <ConfidenceMeter
                    confidence={topic.retention_confidence}
                    uncertainty={topic.retention_uncertainty}
                  />
                </div>
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-300">
                {topic.forgetting_risk.explainable_ai?.why_at_risk}
              </p>
              <p className="text-[11px] italic text-slate-400">
                {topic.forgetting_risk.explainable_ai?.measured_vs_predicted_note}
              </p>
              <Link to="/research" className="inline-block text-xs font-medium text-[#6558E8] hover:underline">
                Open What-If Simulator &amp; Full XAI →
              </Link>
            </div>
          ) : null}

          {topic.dependency_impact && topic.dependency_impact.length > 0 ? (
            <div className="memora-card border-[#E35D6A]/30 bg-[#E35D6A]/5 p-5">
              <h3 className="text-sm font-semibold text-[#E35D6A]">Dependency Impact Alert</h3>
              <div className="mt-2 space-y-2 text-xs">
                {topic.dependency_impact.map((al: any, idx: number) => (
                  <p key={idx} className="text-slate-700 dark:text-slate-200">
                    {al.recommended_action}
                  </p>
                ))}
              </div>
            </div>
          ) : null}

          <div className="memora-card border-[#6558E8]/30 p-5">
            <h3 className="flex items-center gap-2 text-sm font-semibold">
              <CalendarClock className="h-4 w-4 text-[#6558E8]" /> Recommended Next Action
            </h3>
            {nextRevision ? (
              <div className="mt-3 space-y-2 text-xs">
                <p className="font-medium text-slate-800 dark:text-slate-100">
                  Revise by {new Date(nextRevision.recommended_date).toLocaleDateString()} ({nextRevision.priority} priority)
                </p>
                <p className="text-slate-500">{nextRevision.reason}</p>
                <Link to="/revisions" className="memora-btn-primary mt-2 w-full text-xs">
                  Open Revision Planner
                </Link>
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-500">
                Complete an assessment to refresh your next spaced revision date.
              </p>
            )}
          </div>

          <div className="memora-card p-5">
            <h3 className="mb-3 text-sm font-semibold">Related Concepts ({topic.subject_name})</h3>
            {topic.related_concepts?.length === 0 ? (
              <p className="text-xs text-slate-500">No other topics in this subject yet.</p>
            ) : (
              <div className="space-y-2">
                {topic.related_concepts.map((r: any) => (
                  <Link
                    key={r.id}
                    to={`/topics/${r.id}`}
                    className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2 text-xs hover:border-[#6558E8]/40 dark:border-slate-800"
                  >
                    <span className="truncate font-medium">{r.name}</span>
                    <RetentionBadge retention={r.current_retention} dataStatus={r.data_status} />
                  </Link>
                ))}
              </div>
            )}
          </div>

          <div className="memora-card p-5">
            <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">
              <Clock className="h-4 w-4 text-[#6558E8]" /> Learning Journey Timeline
            </h3>
            <div className="space-y-3 border-l-2 border-slate-200 pl-3.5 dark:border-slate-700">
              {topic.timeline?.map((item: any, idx: number) => (
                <div key={idx} className="relative text-xs">
                  <span className="absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full bg-[#6558E8]" />
                  <p className="font-semibold text-slate-800 dark:text-slate-100">{item.title}</p>
                  <p className="text-slate-500">{item.detail}</p>
                  <p className="text-[10px] text-slate-400">{new Date(item.date).toLocaleString()}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </AppLayout>
  );
};
