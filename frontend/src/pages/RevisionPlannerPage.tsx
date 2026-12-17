import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  CalendarClock,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ClipboardCheck,
  RefreshCw,
} from "lucide-react";
import { apiRequest } from "../api/client";
import { AppLayout } from "../components/Layout";
import { EmptyState, PageHeader, PriorityBadge, RetentionBadge } from "../components/UI";
import { RevisionTask } from "../types";

interface PlannerData {
  today_revisions: RevisionTask[];
  upcoming_revisions: RevisionTask[];
  high_priority_topics: RevisionTask[];
  completed_revisions: RevisionTask[];
}

export const RevisionPlannerPage: React.FC = () => {
  const navigate = useNavigate();
  const [planner, setPlanner] = useState<PlannerData | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [expandedPractice, setExpandedPractice] = useState<Record<number, boolean>>({});
  const [methodByTask, setMethodByTask] = useState<Record<number, string>>({});
  const [completingId, setCompletingId] = useState<number | null>(null);

  const loadPlanner = async () => {
    setLoading(true);
    try {
      const data = await apiRequest<PlannerData>("/api/revisions");
      setPlanner(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPlanner().catch(() => {});
  }, []);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      const data = await apiRequest<PlannerData>("/api/revisions/refresh", { method: "POST" });
      setPlanner(data);
    } finally {
      setRefreshing(false);
    }
  };

  const handleCompleteAndReassess = async (task: RevisionTask, launchQuiz: boolean) => {
    setCompletingId(task.id);
    try {
      await apiRequest(`/api/revisions/${task.id}/complete`, {
        method: "POST",
        body: JSON.stringify({
          duration_minutes: 20,
          revision_method: methodByTask[task.id] || "active_recall",
          notes: "Adaptive revision completed",
        }),
      });
      if (launchQuiz) {
        navigate(`/assessments?topicId=${task.topic_id}`);
      } else {
        await loadPlanner();
      }
    } finally {
      setCompletingId(null);
    }
  };

  const renderTaskCard = (task: RevisionTask, isCompleted = false) => {
    const showPractice = !!expandedPractice[task.id];
    return (
      <div key={task.id} className="memora-card p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span
                className="rounded-md px-2 py-0.5 text-[11px] font-semibold"
                style={{ backgroundColor: `${task.subject_color}18`, color: task.subject_color }}
              >
                {task.subject_name}
              </span>
              <PriorityBadge priority={task.priority} />
              <RetentionBadge retention={task.current_retention} dataStatus={task.data_status} />
            </div>
            <Link to={`/topics/${task.topic_id}`} className="mt-2 block text-base font-semibold hover:text-[#6558E8]">
              {task.topic_name}
            </Link>
            <p className="mt-1 text-xs text-slate-500">
              Recommended date: <strong>{new Date(task.recommended_date).toLocaleDateString()}</strong>
            </p>
          </div>

          {!isCompleted ? (
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={methodByTask[task.id] || "active_recall"}
                onChange={(e) => setMethodByTask((prev) => ({ ...prev, [task.id]: e.target.value }))}
                className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                title="Revision method tracked for Revision Effectiveness Intelligence"
              >
                <option value="active_recall">Active Recall</option>
                <option value="quiz_practice">Quiz Practice</option>
                <option value="flashcards">Flashcards</option>
                <option value="notes_review">Notes Review</option>
              </select>
              <button
                onClick={() => handleCompleteAndReassess(task, false)}
                disabled={completingId === task.id}
                className="memora-btn-secondary text-xs"
              >
                <CheckCircle2 className="h-3.5 w-3.5 text-[#16A37A]" /> Mark Revised
              </button>
              <button
                onClick={() => handleCompleteAndReassess(task, true)}
                disabled={completingId === task.id}
                className="memora-btn-primary text-xs"
              >
                <ClipboardCheck className="h-3.5 w-3.5" /> Revise &amp; Reassess
              </button>
            </div>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-full bg-[#16A37A]/12 px-2.5 py-1 text-xs font-medium text-[#16A37A]">
              <CheckCircle2 className="h-3.5 w-3.5" /> Completed{" "}
              {task.completed_at ? new Date(task.completed_at).toLocaleDateString() : ""}
            </span>
          )}
        </div>

        <p className="mt-3 rounded-xl bg-slate-50/80 px-3.5 py-2.5 text-xs text-slate-600 dark:bg-slate-800/50 dark:text-slate-300">
          <strong>Why now:</strong> {task.reason}
        </p>

        {task.practice_questions?.length > 0 ? (
          <div className="mt-3">
            <button
              type="button"
              onClick={() =>
                setExpandedPractice((prev) => ({ ...prev, [task.id]: !prev[task.id] }))
              }
              className="inline-flex items-center gap-1 text-xs font-medium text-[#6558E8] hover:underline"
            >
              {showPractice ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
              {showPractice ? "Hide Warm-up Practice Questions" : `Show ${task.practice_questions.length} Warm-up Practice Questions`}
            </button>
            {showPractice ? (
              <div className="mt-2.5 space-y-2">
                {task.practice_questions.map((pq, i) => (
                  <div key={i} className="rounded-xl border border-slate-100 p-3 text-xs dark:border-slate-800">
                    <p className="font-medium text-slate-800 dark:text-slate-100">{pq.prompt}</p>
                    <details className="mt-1.5 text-slate-500">
                      <summary className="cursor-pointer font-medium text-[#6558E8]">Reveal Answer</summary>
                      <p className="mt-1 font-semibold text-[#16A37A]">{pq.correct_answer}</p>
                      <p className="mt-0.5">{pq.explanation}</p>
                    </details>
                  </div>
                ))}
              </div>
            ) : null}
          </div>
        ) : null}
      </div>
    );
  };

  return (
    <AppLayout>
      <PageHeader
        title="Adaptive Revision Planner"
        subtitle="Dynamic revision schedules personalized from your retention decay rate and assessment scores."
        actions={
          <button onClick={handleRefresh} disabled={refreshing} className="memora-btn-secondary">
            <RefreshCw className={`h-4 w-4 ${refreshing ? "animate-spin" : ""}`} />
            Recalculate Schedule
          </button>
        }
      />

      {loading ? (
        <div className="memora-card h-56 animate-pulse bg-slate-100/70 dark:bg-slate-800/40" />
      ) : !planner ||
        (planner.today_revisions.length === 0 &&
          planner.upcoming_revisions.length === 0 &&
          planner.completed_revisions.length === 0) ? (
        <EmptyState
          icon={<CalendarClock className="h-6 w-6" />}
          title="No revision schedules yet"
          description="Confirm studied topics and complete a baseline assessment so MEMORA AI can calculate your personalized spaced revision dates."
          action={<Link to="/upload" className="memora-btn-primary">Upload Study Material</Link>}
        />
      ) : (
        <div className="space-y-8">
          <section>
            <h2 className="mb-3 text-base font-semibold">Today&apos;s Revision ({planner.today_revisions.length})</h2>
            {planner.today_revisions.length === 0 ? (
              <div className="memora-card p-5 text-xs text-slate-500">No urgent revisions due today.</div>
            ) : (
              <div className="space-y-3">{planner.today_revisions.map((t) => renderTaskCard(t))}</div>
            )}
          </section>

          <section>
            <h2 className="mb-3 text-base font-semibold">High Priority Topics ({planner.high_priority_topics.length})</h2>
            {planner.high_priority_topics.length === 0 ? (
              <div className="memora-card p-5 text-xs text-slate-500">No high-priority decay alerts right now.</div>
            ) : (
              <div className="space-y-3">{planner.high_priority_topics.map((t) => renderTaskCard(t))}</div>
            )}
          </section>

          <section>
            <h2 className="mb-3 text-base font-semibold">Upcoming Revisions ({planner.upcoming_revisions.length})</h2>
            {planner.upcoming_revisions.length === 0 ? (
              <div className="memora-card p-5 text-xs text-slate-500">No upcoming revisions queued.</div>
            ) : (
              <div className="space-y-3">{planner.upcoming_revisions.map((t) => renderTaskCard(t))}</div>
            )}
          </section>

          <section>
            <h2 className="mb-3 text-base font-semibold">Completed Revisions ({planner.completed_revisions.length})</h2>
            {planner.completed_revisions.length === 0 ? (
              <div className="memora-card p-5 text-xs text-slate-500">No revisions completed yet.</div>
            ) : (
              <div className="space-y-3">
                {planner.completed_revisions.slice(0, 8).map((t) => renderTaskCard(t, true))}
              </div>
            )}
          </section>
        </div>
      )}
    </AppLayout>
  );
};
