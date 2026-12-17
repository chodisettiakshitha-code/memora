import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BarChart3, BrainCircuit, TrendingDown, TrendingUp } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../api/client";
import { AppLayout } from "../components/Layout";
import { EmptyState, PageHeader, RetentionBadge } from "../components/UI";
import { Subject, TopicItem } from "../types";

export const AnalyticsPage: React.FC = () => {
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [topics, setTopics] = useState<TopicItem[]>([]);
  const [subjectId, setSubjectId] = useState("");
  const [topicId, setTopicId] = useState("");
  const [days, setDays] = useState(30);
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiRequest<Subject[]>("/api/subjects"),
      apiRequest<TopicItem[]>("/api/topics"),
    ]).then(([s, t]) => {
      setSubjects(s);
      setTopics(t);
    });
  }, []);

  useEffect(() => {
    setLoading(true);
    const params = new URLSearchParams({ days: String(days) });
    if (subjectId) params.set("subject_id", subjectId);
    if (topicId) params.set("topic_id", topicId);

    apiRequest(`/api/analytics?${params.toString()}`)
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, [subjectId, topicId, days]);

  const heatColor = (val: number) => {
    if (val >= 80) return "bg-[#16A37A]/20 text-[#16A37A]";
    if (val >= 65) return "bg-[#E8A23A]/20 text-[#b77715] dark:text-[#E8A23A]";
    return "bg-[#E35D6A]/20 text-[#E35D6A]";
  };

  return (
    <AppLayout>
      <PageHeader
        title="Knowledge Analytics"
        subtitle="Track retention trajectories, subject mastery, decay forecasts, and revision impact."
      />

      {/* Filter Bar */}
      <div className="memora-card mb-6 grid gap-3 p-4 sm:grid-cols-3">
        <div>
          <label className="mb-1 block text-[11px] font-medium text-slate-500">Subject Filter</label>
          <select
            value={subjectId}
            onChange={(e) => {
              setSubjectId(e.target.value);
              setTopicId("");
            }}
            className="memora-input"
          >
            <option value="">All Subjects</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-[11px] font-medium text-slate-500">Topic Filter</label>
          <select
            value={topicId}
            onChange={(e) => setTopicId(e.target.value)}
            className="memora-input"
          >
            <option value="">All Topics</option>
            {topics
              .filter((t) => !subjectId || String(t.subject_id) === subjectId)
              .map((t) => (
                <option key={t.id} value={t.id}>{t.name}</option>
              ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-[11px] font-medium text-slate-500">Date Range</label>
          <select
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="memora-input"
          >
            <option value={7}>Last 7 Days</option>
            <option value={30}>Last 30 Days</option>
            <option value={90}>Last 90 Days</option>
          </select>
        </div>
      </div>

      {loading ? (
        <div className="memora-card h-64 animate-pulse bg-slate-100/70 dark:bg-slate-800/40" />
      ) : !data || data.total_topics === 0 ? (
        <EmptyState
          icon={<BarChart3 className="h-6 w-6" />}
          title="No analytics data yet"
          description="Confirm topics and complete a baseline assessment to unlock ML retention analytics, decay curves, and heatmaps."
          action={<Link to="/upload" className="memora-btn-primary">Upload Study Material</Link>}
        />
      ) : (
        <div className="space-y-6">
          {/* A. Overall Retention Summary */}
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="memora-card p-5">
              <p className="text-xs text-slate-500">A. Overall Knowledge Retention</p>
              <p className="mt-1.5 text-2xl font-bold">
                {data.overall_retention !== null ? `~${data.overall_retention}%` : "Collecting learning data"}
              </p>
              <p className="mt-1 text-xs text-slate-400">
                Calibrated topics: {data.calibrated_topics} / {data.total_topics}
              </p>
            </div>
            <div className="memora-card p-5">
              <p className="text-xs text-slate-500">Prediction Engine Status</p>
              <p className="mt-1.5 flex items-center gap-2 text-lg font-semibold text-[#6558E8] capitalize">
                <BrainCircuit className="h-5 w-5" />
                {String(data.data_status).replace(/_/g, " ")}
              </p>
              <p className="mt-1 text-xs text-slate-400">Ebbinghaus + BKT + Scikit-learn GBR/RF</p>
            </div>
            <div className="memora-card p-5">
              <p className="text-xs text-slate-500">Completed Assessments</p>
              <p className="mt-1.5 text-2xl font-bold">{data.assessment_history.length}</p>
              <p className="mt-1 text-xs text-slate-400">In selected {days}-day window</p>
            </div>
          </div>

          {/* B & D: Subject-wise Retention & Knowledge Decay Trends */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="memora-card p-6">
              <h2 className="mb-1 text-base font-semibold">B. Subject-wise Retention</h2>
              <p className="mb-4 text-xs text-slate-500">Estimated retention vs latest assessment score</p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.subject_breakdown.filter((s: any) => s.topic_count > 0)}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" opacity={0.5} />
                    <XAxis dataKey="subject_name" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="avg_retention" name="Est. Retention %" fill="#6558E8" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="avg_latest_score" name="Latest Score %" fill="#16A37A" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="memora-card p-6">
              <h2 className="mb-1 text-base font-semibold">D. Knowledge Decay Trends</h2>
              <p className="mb-4 text-xs text-slate-500">Historical retention vs predicted future score</p>
              {data.decay_trends.length === 0 ? (
                <div className="flex h-64 items-center justify-center rounded-xl bg-slate-50/70 text-xs text-slate-500 dark:bg-slate-800/40">
                  Collecting learning data — take assessments across days to build decay trends.
                </div>
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.decay_trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" opacity={0.5} />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Line type="monotone" dataKey="avg_retention" name="Est. Retention %" stroke="#6558E8" strokeWidth={2.5} />
                      <Line type="monotone" dataKey="avg_predicted_score" name="5-Day Forecast %" stroke="#E8A23A" strokeWidth={2} strokeDasharray="4 4" />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          {/* C & E: Topic Comparison & Assessment History */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="memora-card p-6">
              <h2 className="mb-1 text-base font-semibold">C. Topic-wise Retention Comparison</h2>
              <p className="mb-4 text-xs text-slate-500">Estimated retention and BKT mastery per topic</p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.topic_retention.filter((t: any) => t.estimated_retention !== null).slice(0, 8)} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" opacity={0.5} />
                    <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <YAxis dataKey="topic_name" type="category" width={130} tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="estimated_retention" name="Est. Retention %" fill="#6558E8" radius={[0, 6, 6, 0]} />
                    <Bar dataKey="bkt_mastery" name="BKT Mastery %" fill="#8B9CF6" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="memora-card p-6">
              <h2 className="mb-1 text-base font-semibold">E. Assessment Performance History</h2>
              <p className="mb-4 text-xs text-slate-500">Actual verified quiz scores over time</p>
              {data.assessment_history.length === 0 ? (
                <div className="flex h-64 items-center justify-center rounded-xl bg-slate-50/70 text-xs text-slate-500 dark:bg-slate-800/40">
                  No completed assessments in this date range.
                </div>
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.assessment_history}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" opacity={0.5} />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Line type="monotone" dataKey="score_percent" name="Score %" stroke="#16A37A" strokeWidth={2.5} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          {/* F & G: Strong/Weak Topics & Revision Effectiveness */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="memora-card p-6">
              <h2 className="mb-4 text-base font-semibold">F. Strong &amp; Weak Topics</h2>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-[#16A37A]">
                    <TrendingUp className="h-3.5 w-3.5" /> Strongest Recall
                  </p>
                  <div className="space-y-2">
                    {data.strong_topics.length === 0 ? (
                      <p className="text-xs text-slate-400">Pending calibration</p>
                    ) : (
                      data.strong_topics.map((t: any) => (
                        <Link key={t.topic_id} to={`/topics/${t.topic_id}`} className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2 text-xs dark:border-slate-800">
                          <span className="truncate pr-2 font-medium">{t.topic_name}</span>
                          <RetentionBadge retention={t.estimated_retention} />
                        </Link>
                      ))
                    )}
                  </div>
                </div>
                <div>
                  <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-[#E35D6A]">
                    <TrendingDown className="h-3.5 w-3.5" /> Needs Reinforcement
                  </p>
                  <div className="space-y-2">
                    {data.weak_topics.length === 0 ? (
                      <p className="text-xs text-slate-400">Pending calibration</p>
                    ) : (
                      data.weak_topics.map((t: any) => (
                        <Link key={t.topic_id} to={`/topics/${t.topic_id}`} className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2 text-xs dark:border-slate-800">
                          <span className="truncate pr-2 font-medium">{t.topic_name}</span>
                          <RetentionBadge retention={t.estimated_retention} />
                        </Link>
                      ))
                    )}
                  </div>
                </div>
              </div>
            </div>

            <div className="memora-card p-6">
              <h2 className="mb-1 text-base font-semibold">G. Revision Effectiveness</h2>
              <p className="mb-4 text-xs text-slate-500">Initial vs latest assessment score after spaced revision</p>
              {data.revision_effectiveness.length === 0 ? (
                <p className="text-xs text-slate-500">Complete initial and follow-up assessments to measure revision lift.</p>
              ) : (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.revision_effectiveness.slice(0, 6)}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" opacity={0.5} />
                      <XAxis dataKey="topic_name" tick={{ fontSize: 10 }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="initial_score" name="Initial %" fill="#8B9CF6" radius={[5, 5, 0, 0]} />
                      <Bar dataKey="latest_score" name="Latest %" fill="#16A37A" radius={[5, 5, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          {/* Retention Heatmap */}
          <div className="memora-card p-6">
            <h2 className="mb-1 text-base font-semibold">14-Day Predicted Retention Heatmap</h2>
            <p className="mb-4 text-xs text-slate-500">
              Projected retention across upcoming days (D+0 to D+14) without additional revision
            </p>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="text-slate-500">
                    <th className="pb-2 pr-4 font-medium">Topic</th>
                    {["D+0", "D+1", "D+3", "D+5", "D+7", "D+10", "D+14"].map((d) => (
                      <th key={d} className="pb-2 text-center font-medium">{d}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.retention_heatmap.map((row: any) => (
                    <tr key={row.topic_id}>
                      <td className="py-2 pr-4 font-medium">
                        <Link to={`/topics/${row.topic_id}`} className="hover:text-[#6558E8]">
                          {row.topic_name}
                        </Link>
                      </td>
                      {row.cells.length === 0 ? (
                        <td colSpan={7} className="py-2 text-center text-slate-400">
                          Collecting baseline data
                        </td>
                      ) : (
                        row.cells.map((c: any) => (
                          <td key={c.label} className="p-1 text-center">
                            <span className={`inline-block w-14 rounded-lg py-1 font-semibold ${heatColor(c.value)}`}>
                              {Math.round(c.value)}%
                            </span>
                          </td>
                        ))
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </AppLayout>
  );
};
