import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BrainCircuit,
  FlaskConical,
  GitBranch,
  Info,
  Play,
  Plus,
  ShieldCheck,
  Sparkles,
  Wand2,
} from "lucide-react";
import {
  Area,
  AreaChart,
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
import { ConceptGraphSVG } from "../components/ConceptGraphSVG";
import { AppLayout } from "../components/Layout";
import { ConfidenceMeter, PageHeader, RetentionBadge, RetentionGauge } from "../components/UI";
import { Subject, TopicItem } from "../types";

type TabKey = "risk" | "graph" | "simulator" | "models" | "experiment";

export const ResearchLabPage: React.FC = () => {
  const [tab, setTab] = useState<TabKey>("risk");
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [topics, setTopics] = useState<TopicItem[]>([]);
  const [subjectFilter, setSubjectFilter] = useState("");
  const [overview, setOverview] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  // Concept Graph controls
  const [selectedNodeId, setSelectedNodeId] = useState<number | null>(null);
  const [prereqId, setPrereqId] = useState("");
  const [depId, setDepId] = useState("");
  const [depRationale, setDepRationale] = useState("");
  const [graphMsg, setGraphMsg] = useState<string | null>(null);

  // What-If Simulator controls
  const [simTopicId, setSimTopicId] = useState("");
  const [simScenario, setSimScenario] = useState("wait_days");
  const [simDays, setSimDays] = useState(7);
  const [simPracticeCount, setSimPracticeCount] = useState(3);
  const [simResult, setSimResult] = useState<any>(null);
  const [simLoading, setSimLoading] = useState(false);

  // Experiment Mode controls
  const [consentChecked, setConsentChecked] = useState(false);
  const [preferredArm, setPreferredArm] = useState("");

  const loadAll = async () => {
    setLoading(true);
    try {
      const q = subjectFilter ? `?subject_id=${subjectFilter}` : "";
      const [ov, sData, tData] = await Promise.all([
        apiRequest(`/api/research/overview${q}`),
        apiRequest<Subject[]>("/api/subjects"),
        apiRequest<TopicItem[]>("/api/topics"),
      ]);
      setOverview(ov);
      setSubjects(sData);
      setTopics(tData);
      if (!simTopicId && tData.length > 0) setSimTopicId(String(tData[0].id));
      if (!prereqId && tData.length >= 2) {
        setPrereqId(String(tData[0].id));
        setDepId(String(tData[1].id));
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll().catch(() => {});
  }, [subjectFilter]);

  const handleAutoInfer = async () => {
    setGraphMsg(null);
    const q = subjectFilter ? `?subject_id=${subjectFilter}` : "";
    const res = await apiRequest(`/api/research/dependencies/auto-infer${q}`, { method: "POST" });
    setGraphMsg(`Inferred ${res.added_count} new prerequisite relationship(s).`);
    await loadAll();
  };

  const handleAddEdge = async (e: React.FormEvent) => {
    e.preventDefault();
    setGraphMsg(null);
    try {
      await apiRequest("/api/research/dependencies", {
        method: "POST",
        body: JSON.stringify({
          prerequisite_topic_id: Number(prereqId),
          dependent_topic_id: Number(depId),
          strength: 0.85,
          rationale: depRationale,
        }),
      });
      setDepRationale("");
      await loadAll();
    } catch (err: any) {
      setGraphMsg(err.message || "Could not add dependency");
    }
  };

  const handleDeleteEdge = async (edgeId: number) => {
    await apiRequest(`/api/research/dependencies/${edgeId}`, { method: "DELETE" });
    await loadAll();
  };

  const handleRunSimulation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!simTopicId && simScenario !== "best_topic_first") return;
    setSimLoading(true);
    try {
      const res = await apiRequest("/api/research/what-if", {
        method: "POST",
        body: JSON.stringify({
          topic_id: Number(simTopicId || 0),
          scenario: simScenario,
          days_ahead: simDays,
          practice_count: simPracticeCount,
        }),
      });
      setSimResult(res);
    } finally {
      setSimLoading(false);
    }
  };

  const handleEnroll = async () => {
    await apiRequest("/api/research/experiment/consent", {
      method: "POST",
      body: JSON.stringify({
        consent_given: consentChecked,
        preferred_arm: preferredArm || null,
      }),
    });
    await loadAll();
  };

  const handleWithdraw = async () => {
    await apiRequest("/api/research/experiment/withdraw", { method: "POST" });
    await loadAll();
  };

  const riskBadgeStyle = (level: string) => {
    if (level === "Critical Risk") return "bg-[#E35D6A]/15 text-[#E35D6A]";
    if (level === "High Risk") return "bg-[#E8A23A]/15 text-[#b77715] dark:text-[#E8A23A]";
    if (level === "Moderate Risk") return "bg-[#6558E8]/12 text-[#6558E8] dark:text-[#8B9CF6]";
    if (level === "Low Risk") return "bg-[#16A37A]/12 text-[#16A37A]";
    return "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300";
  };

  const riskItems = overview?.forgetting_risks?.topics || [];
  const riskDist = overview?.forgetting_risks?.distribution || [];
  const graph = overview?.concept_graph || { nodes: [], edges: [], impact_alerts: [] };
  const revIntel = overview?.revision_intelligence;
  const modelComp = overview?.model_comparison;
  const experiment = overview?.experiment;

  const selectedNode = graph.nodes?.find((n: any) => n.id === selectedNodeId);
  const selectedNodeImpact = graph.impact_alerts?.find((a: any) => a.foundation_topic_id === selectedNodeId);

  return (
    <AppLayout>
      <PageHeader
        title="Advanced Research Lab"
        subtitle="Concept dependency intelligence, forgetting risk XAI, What-If simulator, model evaluation, and controlled learning experiments."
        actions={
          <select
            value={subjectFilter}
            onChange={(e) => setSubjectFilter(e.target.value)}
            className="memora-input w-48 py-2 text-xs"
          >
            <option value="">All Subjects</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
        }
      />

      {/* Tabs */}
      <div className="mb-6 flex flex-wrap gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
        {[
          { key: "risk", label: "Forgetting Risk & XAI", icon: AlertTriangle },
          { key: "graph", label: "Concept Dependency Graph", icon: GitBranch },
          { key: "simulator", label: "What-If Simulator", icon: Sparkles },
          { key: "models", label: "Revision & Model Eval", icon: BrainCircuit },
          { key: "experiment", label: "Experiment Mode", icon: FlaskConical },
        ].map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            onClick={() => setTab(key as TabKey)}
            className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-medium transition ${
              tab === key
                ? "bg-[#6558E8] text-white shadow-xs"
                : "bg-white text-slate-600 hover:bg-slate-100 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="memora-card h-64 animate-pulse bg-slate-100/70 dark:bg-slate-800/40" />
      ) : (
        <>
          {/* TAB 1: FORGETTING RISK & EXPLAINABLE AI */}
          {tab === "risk" ? (
            <div className="space-y-6">
              <div className="grid gap-6 lg:grid-cols-12">
                <div className="memora-card p-6 lg:col-span-5">
                  <h2 className="mb-1 text-base font-semibold">Forgetting Risk Distribution</h2>
                  <p className="mb-4 text-xs text-slate-500">
                    Predicted forgetting risk across confirmed topics (distinct from quiz scores)
                  </p>
                  <div className="h-56">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={riskDist}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" opacity={0.5} />
                        <XAxis dataKey="risk_level" tick={{ fontSize: 10 }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Bar dataKey="count" name="Topics" fill="#6558E8" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="memora-card p-6 lg:col-span-7">
                  <h2 className="mb-1 text-base font-semibold">Knowledge Dependency Impact Alerts</h2>
                  <p className="mb-4 text-xs text-slate-500">
                    When a foundational topic weakens, dependent concepts below may require reassessment
                  </p>
                  {graph.impact_alerts.length === 0 ? (
                    <div className="rounded-xl bg-slate-50/70 p-4 text-xs text-slate-500 dark:bg-slate-800/40">
                      No cascading prerequisite risk detected. Link prerequisite concepts in the Concept Dependency Graph tab to monitor downstream impact.
                    </div>
                  ) : (
                    <div className="space-y-3">
                      {graph.impact_alerts.map((al: any) => (
                        <div key={al.foundation_topic_id} className="rounded-xl border border-[#E35D6A]/30 bg-[#E35D6A]/5 p-4 text-xs">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-[#E35D6A]">
                              Weak Foundation: {al.foundation_topic_name}
                            </span>
                            <span>
                              {al.foundation_retention !== null ? `~${al.foundation_retention}% est.` : ""}
                            </span>
                          </div>
                          <p className="mt-1.5 text-slate-700 dark:text-slate-200">{al.recommended_action}</p>
                          <div className="mt-2 flex flex-wrap gap-1.5">
                            {al.affected_concepts.map((c: any) => (
                              <Link
                                key={c.topic_id}
                                to={`/topics/${c.topic_id}`}
                                className="rounded-lg bg-white px-2.5 py-1 font-medium text-slate-700 shadow-xs hover:text-[#6558E8] dark:bg-slate-800 dark:text-slate-200"
                              >
                                {c.topic_name} (impact {Math.round(c.impact_weight * 100)}%)
                              </Link>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Prediction Confidence Visualization */}
              {riskItems.length > 0 ? (
                <div className="memora-card p-6">
                  <div className="mb-4 flex items-center justify-between">
                    <div>
                      <h2 className="text-base font-semibold">Prediction Confidence &amp; Uncertainty Visualization</h2>
                      <p className="text-xs text-slate-500">
                        Comparing model confidence (%) and uncertainty margin (±%) across your topics
                      </p>
                    </div>
                  </div>
                  <div className="h-56">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={riskItems.slice(0, 8).map((r: any) => ({
                          name: r.topic_name.length > 18 ? `${r.topic_name.slice(0, 17)}…` : r.topic_name,
                          confidence_pct: Math.round((r.model_confidence || 0.25) * 100),
                          uncertainty_pct: r.uncertainty_band || 20,
                        }))}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" opacity={0.5} />
                        <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                        <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Bar dataKey="confidence_pct" name="Model Confidence %" fill="#16A37A" radius={[6, 6, 0, 0]} />
                        <Bar dataKey="uncertainty_pct" name="Uncertainty (±%)" fill="#E8A23A" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              ) : null}

              {/* Explainable AI Cards */}
              <div className="space-y-4">
                <h2 className="text-base font-semibold">Explainable AI (XAI) — Topic Risk Breakdown</h2>
                {riskItems.length === 0 ? (
                  <div className="memora-card p-6 text-xs text-slate-500">No confirmed topics yet.</div>
                ) : (
                  riskItems.map((item: any) => (
                    <div key={item.topic_id} className="memora-card p-5">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${riskBadgeStyle(item.risk_level)}`}>
                              {item.risk_level}
                            </span>
                            <span className="text-xs text-slate-500">{item.subject_name}</span>
                            {item.risk_score !== null ? (
                              <span className="text-xs font-medium text-slate-500">Risk Index: {item.risk_score}/100</span>
                            ) : null}
                          </div>
                          <Link to={`/topics/${item.topic_id}`} className="mt-1.5 block text-base font-semibold hover:text-[#6558E8]">
                            {item.topic_name}
                          </Link>
                        </div>

                        <div className="flex items-center gap-4 text-right text-xs">
                          <div className="w-36 hidden sm:block">
                            <ConfidenceMeter confidence={item.model_confidence} uncertainty={item.uncertainty_band} />
                          </div>
                          <div>
                            <p className="font-semibold text-slate-800 dark:text-slate-100">
                              Measured Last Quiz: {item.measured_performance ? `${item.measured_performance.latest_score}%` : "Not assessed"}
                            </p>
                            <p className="text-slate-500">
                              Predicted Retention: {item.predicted_retention !== null ? `~${item.predicted_retention}% (±${item.uncertainty_band}%)` : "Collecting data"}
                            </p>
                          </div>
                          <RetentionGauge value={item.predicted_retention} size={46} />
                        </div>
                      </div>

                      <div className="mt-4 grid gap-4 rounded-xl bg-slate-50/80 p-4 text-xs dark:bg-slate-800/40 lg:grid-cols-2">
                        <div className="space-y-2">
                          <p><strong>Why this classification:</strong> {item.explainable_ai.why_at_risk}</p>
                          <p><strong>Recommended action:</strong> {item.explainable_ai.recommended_action}</p>
                          <p className="text-slate-500">{item.explainable_ai.confidence_statement}</p>
                          <p className="text-[11px] italic text-slate-500">{item.explainable_ai.measured_vs_predicted_note}</p>
                        </div>
                        <div>
                          <p className="mb-2 font-semibold text-slate-700 dark:text-slate-200">Historical Signals Influencing Prediction</p>
                          <div className="grid gap-1.5 sm:grid-cols-2">
                            {item.explainable_ai.influencing_data.map((sig: any, i: number) => (
                              <div key={i} className="flex items-center justify-between rounded-lg bg-white px-2.5 py-1.5 dark:bg-slate-900">
                                <span className="text-slate-500">{sig.factor}</span>
                                <span className="font-semibold">{sig.value}</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          ) : null}

          {/* TAB 2: CONCEPT DEPENDENCY GRAPH */}
          {tab === "graph" ? (
            <div className="space-y-6">
              <div className="memora-card p-6">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-base font-semibold">Interactive Concept Dependency Graph</h2>
                    <p className="text-xs text-slate-500">
                      Prerequisite → dependent knowledge chains. Click any node to inspect cascading impact.
                    </p>
                  </div>
                  <button onClick={handleAutoInfer} className="memora-btn-secondary text-xs">
                    <Wand2 className="h-3.5 w-3.5 text-[#6558E8]" /> Auto-Infer Prerequisites
                  </button>
                </div>

                {graphMsg ? (
                  <div className="mb-4 rounded-xl bg-[#6558E8]/10 px-3.5 py-2 text-xs font-medium text-[#6558E8]">
                    {graphMsg}
                  </div>
                ) : null}

                <ConceptGraphSVG
                  nodes={graph.nodes}
                  edges={graph.edges}
                  selectedNodeId={selectedNodeId}
                  onSelectNode={setSelectedNodeId}
                  onDeleteEdge={handleDeleteEdge}
                />

                {selectedNode ? (
                  <div className="mt-4 rounded-xl border border-[#6558E8]/30 bg-[#6558E8]/5 p-4 text-xs">
                    <div className="flex items-center justify-between">
                      <Link to={`/topics/${selectedNode.id}`} className="text-sm font-semibold text-[#6558E8] hover:underline">
                        {selectedNode.name}
                      </Link>
                      <RetentionBadge retention={selectedNode.current_retention} dataStatus={selectedNode.data_status} />
                    </div>
                    {selectedNodeImpact ? (
                      <p className="mt-2 text-[#E35D6A]">
                        <strong>Cascading Impact:</strong> {selectedNodeImpact.recommended_action}
                      </p>
                    ) : (
                      <p className="mt-2 text-slate-600 dark:text-slate-300">
                        Click &ldquo;{selectedNode.name}&rdquo; to inspect its full decay trajectory or link dependent concepts below.
                      </p>
                    )}
                  </div>
                ) : null}
              </div>

              {/* Add Prerequisite Edge */}
              <form onSubmit={handleAddEdge} className="memora-card grid gap-3 p-5 md:grid-cols-4 md:items-end">
                <div>
                  <label className="mb-1 block text-xs font-medium">Prerequisite Topic</label>
                  <select value={prereqId} onChange={(e) => setPrereqId(e.target.value)} className="memora-input">
                    {topics.map((t) => (
                      <option key={t.id} value={t.id}>{t.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium">Dependent Topic</label>
                  <select value={depId} onChange={(e) => setDepId(e.target.value)} className="memora-input">
                    {topics.map((t) => (
                      <option key={t.id} value={t.id}>{t.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium">Rationale (optional)</label>
                  <input
                    type="text"
                    value={depRationale}
                    onChange={(e) => setDepRationale(e.target.value)}
                    placeholder="e.g., Functions are required before Recursion"
                    className="memora-input"
                  />
                </div>
                <button type="submit" disabled={topics.length < 2} className="memora-btn-primary h-[42px]">
                  <Plus className="h-4 w-4" /> Link Prerequisite
                </button>
              </form>
            </div>
          ) : null}

          {/* TAB 3: WHAT-IF KNOWLEDGE SIMULATOR */}
          {tab === "simulator" ? (
            <div className="space-y-6">
              <form onSubmit={handleRunSimulation} className="memora-card grid gap-3 p-5 md:grid-cols-4 md:items-end">
                <div>
                  <label className="mb-1 block text-xs font-medium">Scenario</label>
                  <select value={simScenario} onChange={(e) => setSimScenario(e.target.value)} className="memora-input">
                    <option value="wait_days">What if I don&apos;t revise for N days?</option>
                    <option value="revise_today">What if I revise it today?</option>
                    <option value="practice_n_times">What if I practice N times?</option>
                    <option value="best_topic_first">Which topic should I revise first?</option>
                  </select>
                </div>

                {simScenario !== "best_topic_first" ? (
                  <div>
                    <label className="mb-1 block text-xs font-medium">Topic</label>
                    <select value={simTopicId} onChange={(e) => setSimTopicId(e.target.value)} className="memora-input">
                      {topics.map((t) => (
                        <option key={t.id} value={t.id}>{t.name}</option>
                      ))}
                    </select>
                  </div>
                ) : null}

                {simScenario !== "best_topic_first" ? (
                  <div className="flex gap-2">
                    <div className="flex-1">
                      <label className="mb-1 block text-xs font-medium">Horizon (days)</label>
                      <input
                        type="number"
                        min={3}
                        max={30}
                        value={simDays}
                        onChange={(e) => setSimDays(Number(e.target.value))}
                        className="memora-input"
                      />
                    </div>
                    {simScenario === "practice_n_times" ? (
                      <div className="flex-1">
                        <label className="mb-1 block text-xs font-medium">Practices</label>
                        <input
                          type="number"
                          min={1}
                          max={7}
                          value={simPracticeCount}
                          onChange={(e) => setSimPracticeCount(Number(e.target.value))}
                          className="memora-input"
                        />
                      </div>
                    ) : null}
                  </div>
                ) : <div className="md:col-span-2" />}

                <button type="submit" disabled={simLoading} className="memora-btn-primary h-[42px]">
                  <Play className="h-4 w-4" /> {simLoading ? "Simulating..." : "Run Simulation"}
                </button>
              </form>

              {simResult ? (
                <div className="memora-card p-6 space-y-4">
                  <div className="rounded-xl bg-[#6558E8]/8 p-4 text-sm font-medium text-slate-900 dark:text-slate-100">
                    {simResult.summary}
                  </div>

                  {simResult.comparison_series?.length > 0 ? (
                    <div className="h-72">
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart data={simResult.comparison_series}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" opacity={0.5} />
                          <XAxis dataKey="day" tick={{ fontSize: 11 }} />
                          <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Area type="monotone" dataKey="upper_bound" name="Upper Uncertainty %" stroke="#8B9CF6" strokeDasharray="3 3" fill="none" />
                          <Area type="monotone" dataKey="with_scenario" name="Simulated Retention %" stroke="#16A37A" strokeWidth={2.5} fill="#16A37A" fillOpacity={0.14} />
                          <Area type="monotone" dataKey="without_revision" name="No-Revision Baseline %" stroke="#E35D6A" strokeWidth={2} strokeDasharray="4 4" fill="none" />
                          <Area type="monotone" dataKey="lower_bound" name="Lower Uncertainty %" stroke="#94A3B8" strokeDasharray="3 3" fill="none" />
                        </AreaChart>
                      </ResponsiveContainer>
                    </div>
                  ) : null}

                  {simResult.ranked_topics?.length > 0 ? (
                    <div className="space-y-2">
                      {simResult.ranked_topics.map((rt: any, idx: number) => (
                        <div key={rt.topic_id} className="flex items-center justify-between rounded-xl border border-slate-100 p-3 text-xs dark:border-slate-800">
                          <div>
                            <span className="mr-2 font-bold text-[#6558E8]">#{idx + 1}</span>
                            <Link to={`/topics/${rt.topic_id}`} className="font-semibold hover:underline">{rt.topic_name}</Link>
                          </div>
                          <div className="text-right text-slate-500">
                            ~{rt.current_retention}% (±{rt.uncertainty}%) · Projected 5d drop: -{rt.projected_drop}%
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : null}

                  <p className="flex items-center gap-2 text-xs text-slate-500">
                    <Info className="h-4 w-4 shrink-0 text-[#6558E8]" />
                    {simResult.disclaimer}
                  </p>
                </div>
              ) : null}
            </div>
          ) : null}

          {/* TAB 4: REVISION EFFECTIVENESS & SCIENTIFIC MODEL COMPARISON */}
          {tab === "models" ? (
            <div className="space-y-6">
              {/* Revision Effectiveness Intelligence */}
              <div className="memora-card p-6">
                <h2 className="mb-1 text-base font-semibold">Revision Effectiveness Intelligence</h2>
                <p className="mb-4 text-xs text-slate-500">{revIntel?.summary_insight}</p>

                <div className="grid gap-4 sm:grid-cols-3 mb-5">
                  <div className="rounded-xl border border-slate-100 p-3.5 text-xs dark:border-slate-800">
                    <span className="text-slate-500">Best Observed Method</span>
                    <p className="mt-1 text-sm font-semibold text-[#16A37A]">
                      {revIntel?.best_method ? `${revIntel.best_method.method_label} (${revIntel.best_method.avg_score_gain >= 0 ? "+" : ""}${revIntel.best_method.avg_score_gain}%)` : "Collecting data"}
                    </p>
                  </div>
                  <div className="rounded-xl border border-slate-100 p-3.5 text-xs dark:border-slate-800">
                    <span className="text-slate-500">Mean Inter-Revision Interval</span>
                    <p className="mt-1 text-sm font-semibold">
                      {revIntel?.avg_days_between_revisions !== null ? `${revIntel.avg_days_between_revisions} days` : "Collecting data"}
                    </p>
                  </div>
                  <div className="rounded-xl border border-slate-100 p-3.5 text-xs dark:border-slate-800">
                    <span className="text-slate-500">Methods Evaluated</span>
                    <p className="mt-1 text-sm font-semibold">{revIntel?.method_effectiveness?.length || 0}</p>
                  </div>
                </div>

                {revIntel?.topic_comparisons?.length > 0 ? (
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={revIntel.topic_comparisons.slice(0, 6)}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" opacity={0.5} />
                        <XAxis dataKey="topic_name" tick={{ fontSize: 10 }} />
                        <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Bar dataKey="before_revision_score" name="Before Revision %" fill="#8B9CF6" radius={[5, 5, 0, 0]} />
                        <Bar dataKey="after_revision_score" name="After Revision %" fill="#6558E8" radius={[5, 5, 0, 0]} />
                        <Bar dataKey="delayed_assessment_score" name="Delayed Retention %" fill="#16A37A" radius={[5, 5, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                ) : null}
              </div>

              {/* Scientific Model Comparison */}
              <div className="memora-card p-6">
                <div className="mb-4">
                  <h2 className="text-base font-semibold">Scientific Model Comparison (Chronological Holdout)</h2>
                  <p className="text-xs text-slate-500">{modelComp?.split_description}</p>
                </div>

                {modelComp?.data_status === "insufficient_data" ? (
                  <div className="rounded-xl bg-slate-50/80 p-5 text-xs text-slate-600 dark:bg-slate-800/40 dark:text-slate-300">
                    <p className="font-semibold">Collecting learning data ({modelComp.total_chronological_pairs}/{modelComp.minimum_required} transitions)</p>
                    <p className="mt-1">{modelComp.conclusion}</p>
                  </div>
                ) : (
                  <div className="space-y-5">
                    <p className="rounded-xl bg-[#6558E8]/8 px-4 py-3 text-xs font-medium text-slate-800 dark:text-slate-100">
                      {modelComp?.conclusion}
                      {modelComp?.auc_note ? ` (${modelComp.auc_note})` : ""}
                    </p>

                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                          <tr>
                            <th className="pb-2.5 font-medium">Model</th>
                            <th className="pb-2.5 font-medium">Family</th>
                            <th className="pb-2.5 font-medium">MAE (%)</th>
                            <th className="pb-2.5 font-medium">RMSE (%)</th>
                            <th className="pb-2.5 font-medium">Accuracy (≥70%)</th>
                            <th className="pb-2.5 font-medium">AUC</th>
                            <th className="pb-2.5 font-medium">Calibration (ECE)</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                          {modelComp?.models?.map((m: any) => (
                            <tr key={m.model_name}>
                              <td className="py-3 font-semibold">{m.model_name}</td>
                              <td className="py-3 text-slate-500">{m.category}</td>
                              <td className="py-3">{m.mae}</td>
                              <td className="py-3 font-semibold text-[#6558E8]">{m.rmse}</td>
                              <td className="py-3">{m.accuracy_pct}%</td>
                              <td className="py-3">{m.auc ?? "—"}</td>
                              <td className="py-3">{m.calibration_ece}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>

                    {modelComp?.predictions_preview?.length > 0 ? (
                      <div className="h-64">
                        <ResponsiveContainer width="100%" height="100%">
                          <LineChart data={modelComp.predictions_preview}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" opacity={0.5} />
                            <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                            <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                            <Tooltip />
                            <Line type="monotone" dataKey="actual_score" name="Actual Score %" stroke="#0F172A" strokeWidth={2.5} />
                            <Line type="monotone" dataKey="ml_pred" name="ML Regression %" stroke="#6558E8" strokeWidth={2} />
                            <Line type="monotone" dataKey="ebbinghaus_pred" name="Ebbinghaus %" stroke="#E8A23A" strokeDasharray="4 4" />
                            <Line type="monotone" dataKey="dkt_pred" name="DKT Exp. %" stroke="#16A37A" strokeDasharray="3 3" />
                          </LineChart>
                        </ResponsiveContainer>
                      </div>
                    ) : null}
                  </div>
                )}
              </div>
            </div>
          ) : null}

          {/* TAB 5: LEARNING EXPERIMENT MODE */}
          {tab === "experiment" ? (
            <div className="memora-card p-6 space-y-5">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h2 className="text-base font-semibold">Controlled Learning Experiment Mode</h2>
                  <p className="mt-1 text-xs text-slate-500">{experiment?.study_protocol}</p>
                </div>
                <ShieldCheck className="h-5 w-5 text-[#16A37A]" />
              </div>

              <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 text-xs text-slate-600 dark:border-slate-700 dark:bg-slate-800/40 dark:text-slate-300">
                <p className="font-semibold text-slate-800 dark:text-slate-100">Research Ethics &amp; Privacy Protection</p>
                <p className="mt-1">{experiment?.ethics_notice}</p>
              </div>

              {!experiment?.enrolled ? (
                <div className="space-y-4 rounded-xl border border-slate-200 p-5 dark:border-slate-800">
                  <label className="flex items-start gap-2.5 text-xs">
                    <input
                      type="checkbox"
                      checked={consentChecked}
                      onChange={(e) => setConsentChecked(e.target.checked)}
                      className="mt-0.5 rounded border-slate-300 text-[#6558E8]"
                    />
                    <span>
                      I provide informed consent to participate in the Adaptive vs. Fixed Spaced Revision study under an anonymized participant ID, and understand I can withdraw at any time.
                    </span>
                  </label>
                  <div className="flex flex-wrap items-center gap-3">
                    <select
                      value={preferredArm}
                      onChange={(e) => setPreferredArm(e.target.value)}
                      className="memora-input w-64 text-xs"
                    >
                      <option value="">Randomized Arm Assignment</option>
                      <option value="adaptive">Adaptive ML Scheduling Arm</option>
                      <option value="fixed">Fixed Interval Scheduling Arm</option>
                    </select>
                    <button
                      onClick={handleEnroll}
                      disabled={!consentChecked}
                      className="memora-btn-primary text-xs"
                    >
                      Join Controlled Experiment
                    </button>
                  </div>
                </div>
              ) : (
                <div className="space-y-5">
                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#16A37A]/30 bg-[#16A37A]/8 p-4 text-xs">
                    <div>
                      <p className="font-semibold text-[#16A37A]">Active Participant: {experiment.anonymized_participant_id}</p>
                      <p className="mt-0.5 text-slate-600 dark:text-slate-300">
                        Assigned Arm: <strong className="uppercase">{experiment.assigned_arm}</strong>
                      </p>
                    </div>
                    <button onClick={handleWithdraw} className="memora-btn-secondary text-xs text-[#E35D6A]">
                      Withdraw Consent
                    </button>
                  </div>

                  <div className="grid gap-4 sm:grid-cols-2">
                    {experiment.arm_comparison?.map((arm: any) => (
                      <div key={arm.arm} className="rounded-xl border border-slate-200 p-4 text-xs dark:border-slate-800">
                        <p className="font-semibold">{arm.arm_label}</p>
                        <p className="mt-2 text-slate-500">Recorded Observations: <strong>{arm.observations_count}</strong></p>
                        <p className="text-slate-500">Avg Immediate Gain: <strong>{arm.avg_immediate_gain !== null ? `${arm.avg_immediate_gain}%` : "Collecting data"}</strong></p>
                        <p className="text-slate-500">Avg Delayed Retention (≥2d): <strong>{arm.avg_delayed_retention !== null ? `${arm.avg_delayed_retention}%` : "Collecting data"}</strong></p>
                      </div>
                    ))}
                  </div>

                  {experiment.observations?.length === 0 ? (
                    <p className="text-xs text-slate-500">
                      No longitudinal observations logged yet. Complete follow-up assessments on your topics to record authentic pre/post/delayed points.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      <p className="text-xs font-semibold">Recorded Longitudinal Observations</p>
                      {experiment.observations.map((o: any) => (
                        <div key={o.id} className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2 text-xs dark:border-slate-800">
                          <span>{o.topic_name} ({o.arm})</span>
                          <span>Pre: {o.pre_score}% → Post: {o.post_score}% ({o.interval_days}d)</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          ) : null}
        </>
      )}
    </AppLayout>
  );
};
