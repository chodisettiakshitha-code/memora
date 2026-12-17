import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Brain,
  CalendarClock,
  CheckCircle2,
  ClipboardCheck,
  FileUp,
  Sparkles,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { AppLayout } from "../components/Layout";
import { EmptyState, PriorityBadge, RetentionBadge, RetentionGauge } from "../components/UI";

interface DashboardData {
  summary: {
    overall_retention: number | null;
    topics_learned: number;
    topics_at_risk: number;
    revisions_due_today: number;
    data_status: string;
  };
  retention_trend: { date: string; retention: number }[];
  subject_performance: {
    subject_id: number;
    subject_name: string;
    color: string;
    topics_count: number;
    avg_retention: number | null;
    avg_score: number | null;
  }[];
  topics_at_risk: {
    id: number;
    name: string;
    subject_name: string;
    current_retention: number;
    predicted_future_score: number;
    uncertainty: number;
  }[];
  today_revisions: {
    id: number;
    topic_id: number;
    topic_name: string;
    priority: string;
    reason: string;
    current_retention: number | null;
  }[];
  recent_activity: {
    type: string;
    title: string;
    detail: string;
    timestamp: string;
    topic_id: number;
  }[];
}

export const DashboardPage: React.FC = () => {
  const { user } = useAuth();
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<DashboardData>("/api/dashboard")
      .then(setData)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const firstName = user?.full_name?.split(" ")[0] || "Student";

  return (
    <AppLayout>
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
            Welcome back, {firstName}
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Let&apos;s understand what you remember today.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Link to="/upload" className="memora-btn-secondary">
            <FileUp className="h-4 w-4 text-[#6558E8]" /> Upload Study Material
          </Link>
          <Link to="/assessments" className="memora-btn-primary">
            <ClipboardCheck className="h-4 w-4" /> Take Assessment
          </Link>
        </div>
      </div>

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="memora-card h-28 animate-pulse bg-slate-100/70 dark:bg-slate-800/40" />
          ))}
        </div>
      ) : !data || data.summary.topics_learned === 0 ? (
        <EmptyState
          icon={<Brain className="h-6 w-6" />}
          title="Your learning memory graph is ready"
          description="Upload a PDF, slides, or notes and select the topics you've studied — or add a topic manually — to run your baseline assessment and start predicting knowledge decay."
          action={
            <div className="flex flex-wrap justify-center gap-3">
              <Link to="/upload" className="memora-btn-primary">
                <FileUp className="h-4 w-4" /> Upload Study Material
              </Link>
              <Link to="/learning" className="memora-btn-secondary">
                <BookOpen className="h-4 w-4" /> Add Topic Manually
              </Link>
            </div>
          }
        />
      ) : (
        <div className="space-y-6">
          {/* Summary Cards */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="memora-card-hover flex items-center justify-between gap-3 p-5">
              <div>
                <span className="text-xs font-medium text-slate-500">Overall Knowledge Retention</span>
                <p className="tabular-nums mt-1.5 text-2xl font-bold text-slate-900 dark:text-white">
                  {data.summary.overall_retention !== null
                    ? `~${data.summary.overall_retention}%`
                    : "Collecting data"}
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  {data.summary.overall_retention !== null
                    ? "ML-estimated across calibrated topics"
                    : "Take a baseline quiz to calibrate"}
                </p>
              </div>
              <RetentionGauge value={data.summary.overall_retention} size={58} />
            </div>

            <div className="memora-card-hover p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Topics Learned</span>
                <BookOpen className="h-4 w-4 text-[#16A37A]" />
              </div>
              <p className="tabular-nums mt-2 text-2xl font-bold text-slate-900 dark:text-white">
                {data.summary.topics_learned}
              </p>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                <div className="h-full rounded-full bg-[#16A37A]" style={{ width: "100%" }} />
              </div>
              <p className="mt-1.5 text-[11px] text-slate-500">Confirmed in your learning history</p>
            </div>

            <div className="memora-card-hover p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Topics at Risk</span>
                <AlertTriangle className="h-4 w-4 text-[#E35D6A]" />
              </div>
              <p className="tabular-nums mt-2 text-2xl font-bold text-[#E35D6A]">{data.summary.topics_at_risk}</p>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                <div
                  className="h-full rounded-full bg-[#E35D6A]"
                  style={{
                    width: `${Math.min(100, (data.summary.topics_at_risk / Math.max(1, data.summary.topics_learned)) * 100)}%`,
                  }}
                />
              </div>
              <p className="mt-1.5 text-[11px] text-slate-500">Estimated retention below 70%</p>
            </div>

            <div className="memora-card-hover p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Revisions Due Today</span>
                <CalendarClock className="h-4 w-4 text-[#E8A23A]" />
              </div>
              <p className="tabular-nums mt-2 text-2xl font-bold text-slate-900 dark:text-white">
                {data.summary.revisions_due_today}
              </p>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                <div
                  className="h-full rounded-full bg-[#E8A23A]"
                  style={{
                    width: `${Math.min(100, (data.summary.revisions_due_today / Math.max(1, data.summary.topics_learned)) * 100)}%`,
                  }}
                />
              </div>
              <p className="mt-1.5 text-[11px] text-slate-500">Adaptive spaced recall tasks</p>
            </div>
          </div>

          {/* Quick Intelligence Strip */}
          <div className="memora-card flex flex-wrap items-center justify-between gap-3 px-5 py-3.5">
            <div className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
              <Sparkles className="h-4 w-4 text-[#6558E8]" />
              <span>
                Explore deeper insights in <strong>Research Lab</strong>: Concept Dependency Graph, Explainable Risk, &amp; What-If Simulator.
              </span>
            </div>
            <Link to="/research" className="inline-flex items-center gap-1 text-xs font-semibold text-[#6558E8] hover:underline">
              Open Research Lab <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {/* Main Charts Row */}
          <div className="grid gap-6 lg:grid-cols-12">
            {/* 1. Knowledge Retention Trend */}
            <div className="memora-card p-6 lg:col-span-7">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold">Knowledge Retention Trend</h2>
                  <p className="text-xs text-slate-500">Estimated memory retention across recorded checkpoints</p>
                </div>
                <Link to="/analytics" className="text-xs font-medium text-[#6558E8] hover:underline">
                  Full Analytics
                </Link>
              </div>
              {data.retention_trend.length === 0 ? (
                <div className="flex h-60 items-center justify-center rounded-xl bg-slate-50/70 text-xs text-slate-500 dark:bg-slate-800/40">
                  Collecting learning data — complete assessments to plot your retention trajectory.
                </div>
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={data.retention_trend}>
                      <defs>
                        <linearGradient id="dashRet" x1="0" y1="0" x2="0" y2="1">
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
                        dataKey="retention"
                        name="Est. Retention %"
                        stroke="#6558E8"
                        strokeWidth={2.5}
                        fill="url(#dashRet)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            {/* 2. Subject-wise Performance */}
            <div className="memora-card p-6 lg:col-span-5">
              <div className="mb-4">
                <h2 className="text-base font-semibold">Subject-wise Performance</h2>
                <p className="text-xs text-slate-500">Average retention vs latest assessment score</p>
              </div>
              {data.subject_performance.filter((s) => s.avg_retention !== null).length === 0 ? (
                <div className="flex h-60 items-center justify-center rounded-xl bg-slate-50/70 text-xs text-slate-500 dark:bg-slate-800/40">
                  Take a baseline assessment to compare performance by subject.
                </div>
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.subject_performance.filter((s) => s.topics_count > 0)}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" opacity={0.5} />
                      <XAxis dataKey="subject_name" tick={{ fontSize: 11 }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="avg_retention" name="Est. Retention %" fill="#6558E8" radius={[6, 6, 0, 0]} />
                      <Bar dataKey="avg_score" name="Latest Score %" fill="#8B9CF6" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          {/* Bottom 3 Sections */}
          <div className="grid gap-6 lg:grid-cols-3">
            {/* 3. Topics That Need Attention */}
            <div className="memora-card p-6">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-base font-semibold">Topics That Need Attention</h2>
                <Link to="/learning" className="text-xs font-medium text-[#6558E8] hover:underline">
                  View all
                </Link>
              </div>
              {data.topics_at_risk.length === 0 ? (
                <div className="rounded-xl bg-slate-50/70 p-4 text-xs text-slate-500 dark:bg-slate-800/40">
                  <CheckCircle2 className="mb-1.5 h-4 w-4 text-[#16A37A]" />
                  No calibrated topics are currently below the 70% retention threshold.
                </div>
              ) : (
                <div className="space-y-3">
                  {data.topics_at_risk.map((t) => (
                    <Link
                      key={t.id}
                      to={`/topics/${t.id}`}
                      className="flex items-center justify-between rounded-xl border border-slate-100 p-3 transition hover:border-[#6558E8]/40 dark:border-slate-800"
                    >
                      <div className="min-w-0 pr-2">
                        <p className="truncate text-sm font-medium">{t.name}</p>
                        <p className="text-xs text-slate-500">{t.subject_name}</p>
                      </div>
                      <RetentionBadge retention={t.current_retention} uncertainty={t.uncertainty} />
                    </Link>
                  ))}
                </div>
              )}
            </div>

            {/* 4. Today's Revision Tasks */}
            <div className="memora-card p-6">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-base font-semibold">Today&apos;s Revision Tasks</h2>
                <Link to="/revisions" className="text-xs font-medium text-[#6558E8] hover:underline">
                  Planner
                </Link>
              </div>
              {data.today_revisions.length === 0 ? (
                <div className="rounded-xl bg-slate-50/70 p-4 text-xs text-slate-500 dark:bg-slate-800/40">
                  You&apos;re all caught up on revisions for today.
                </div>
              ) : (
                <div className="space-y-3">
                  {data.today_revisions.map((r) => (
                    <div
                      key={r.id}
                      className="rounded-xl border border-slate-100 p-3 dark:border-slate-800"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <Link to={`/topics/${r.topic_id}`} className="truncate text-sm font-medium hover:text-[#6558E8]">
                          {r.topic_name}
                        </Link>
                        <PriorityBadge priority={r.priority} />
                      </div>
                      <p className="mt-1 line-clamp-2 text-xs text-slate-500">{r.reason}</p>
                      <Link
                        to="/revisions"
                        className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-[#6558E8] hover:underline"
                      >
                        Start Revision <ArrowRight className="h-3 w-3" />
                      </Link>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* 5. Recent Learning Activity */}
            <div className="memora-card p-6">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-base font-semibold">Recent Learning Activity</h2>
                <Link to="/assistant" className="inline-flex items-center gap-1 text-xs font-medium text-[#6558E8] hover:underline">
                  <Sparkles className="h-3 w-3" /> Ask AI
                </Link>
              </div>
              {data.recent_activity.length === 0 ? (
                <p className="text-xs text-slate-500">No activity recorded yet.</p>
              ) : (
                <div className="space-y-3">
                  {data.recent_activity.map((act, idx) => (
                    <Link
                      key={idx}
                      to={`/topics/${act.topic_id}`}
                      className="block rounded-xl border border-slate-100 p-3 transition hover:bg-slate-50/70 dark:border-slate-800 dark:hover:bg-slate-800/40"
                    >
                      <p className="text-xs font-semibold text-slate-800 dark:text-slate-100">{act.title}</p>
                      <div className="mt-1 flex items-center justify-between text-[11px] text-slate-500">
                        <span>{act.detail}</span>
                        <span>{new Date(act.timestamp).toLocaleDateString()}</span>
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </AppLayout>
  );
};
