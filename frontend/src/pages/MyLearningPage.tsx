import React, { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  BookOpen,
  CheckCircle2,
  ClipboardCheck,
  Edit3,
  FileUp,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { apiRequest } from "../api/client";
import { AppLayout } from "../components/Layout";
import { EmptyState, PageHeader, RetentionBadge } from "../components/UI";
import { Subject, TopicItem } from "../types";

export const MyLearningPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [topics, setTopics] = useState<TopicItem[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [subjectFilter, setSubjectFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [loading, setLoading] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingTopic, setEditingTopic] = useState<TopicItem | null>(null);
  const [formName, setFormName] = useState("");
  const [formSubjectId, setFormSubjectId] = useState<string>("");
  const [formDesc, setFormDesc] = useState("");
  const [formExcerpt, setFormExcerpt] = useState("");
  const [formDate, setFormDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [formSubtopics, setFormSubtopics] = useState("");
  const [saving, setSaving] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (subjectFilter) params.set("subject_id", subjectFilter);
      if (statusFilter) params.set("status", statusFilter);
      if (search.trim()) params.set("search", search.trim());
      const [tData, sData] = await Promise.all([
        apiRequest<TopicItem[]>(`/api/topics?${params.toString()}`),
        apiRequest<Subject[]>("/api/subjects"),
      ]);
      setTopics(tData);
      setSubjects(sData);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [subjectFilter, statusFilter]);

  const openCreateModal = () => {
    setEditingTopic(null);
    setFormName("");
    setFormSubjectId(subjects[0]?.id ? String(subjects[0].id) : "");
    setFormDesc("");
    setFormExcerpt("");
    setFormDate(new Date().toISOString().slice(0, 10));
    setFormSubtopics("");
    setModalOpen(true);
  };

  const openEditModal = (t: TopicItem) => {
    setEditingTopic(t);
    setFormName(t.name);
    setFormSubjectId(t.subject_id ? String(t.subject_id) : "");
    setFormDesc(t.description);
    setFormExcerpt("");
    setFormDate(t.learning_date.slice(0, 10));
    setModalOpen(true);
  };

  const handleSaveTopic = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (editingTopic) {
        await apiRequest(`/api/topics/${editingTopic.id}`, {
          method: "PUT",
          body: JSON.stringify({
            name: formName,
            subject_id: formSubjectId ? Number(formSubjectId) : null,
            description: formDesc,
            learning_date: `${formDate}T12:00:00Z`,
          }),
        });
      } else {
        const subtopics = formSubtopics
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean);
        await apiRequest("/api/topics", {
          method: "POST",
          body: JSON.stringify({
            name: formName,
            subject_id: formSubjectId ? Number(formSubjectId) : null,
            description: formDesc,
            source_excerpt: formExcerpt || formDesc,
            learning_date: `${formDate}T12:00:00Z`,
            subtopics,
          }),
        });
      }
      setModalOpen(false);
      await loadData();
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number) => {
    await apiRequest(`/api/topics/${id}`, { method: "DELETE" });
    setTopics((prev) => prev.filter((t) => t.id !== id));
  };

  const handleMarkSession = async (topicId: number) => {
    await apiRequest(`/api/topics/${topicId}/sessions`, {
      method: "POST",
      body: JSON.stringify({
        session_type: "revision",
        duration_minutes: 25,
        notes: "Completed study session from My Learning",
        completed: true,
      }),
    });
    await loadData();
  };

  const filteredTopics = topics.filter((t) =>
    search.trim() ? t.name.toLowerCase().includes(search.toLowerCase()) || t.description.toLowerCase().includes(search.toLowerCase()) : true
  );

  return (
    <AppLayout>
      <PageHeader
        title="My Learning"
        subtitle="Manage confirmed topics, subtopics, and track retention across your subjects."
        actions={
          <>
            <Link to="/upload" className="memora-btn-secondary">
              <FileUp className="h-4 w-4 text-[#6558E8]" /> From Study Material
            </Link>
            <button onClick={openCreateModal} className="memora-btn-primary">
              <Plus className="h-4 w-4" /> Add Topic Manually
            </button>
          </>
        }
      />

      {/* Filter Bar */}
      <div className="memora-card mb-6 flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter topics by name or description..."
            className="memora-input pl-9"
          />
        </div>
        <select
          value={subjectFilter}
          onChange={(e) => setSubjectFilter(e.target.value)}
          className="memora-input sm:w-52"
        >
          <option value="">All Subjects</option>
          {subjects.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="memora-input sm:w-44"
        >
          <option value="">All Statuses</option>
          <option value="needs_revision">Needs Revision</option>
          <option value="active">Active</option>
          <option value="mastered">Mastered</option>
        </select>
      </div>

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="memora-card h-48 animate-pulse bg-slate-100/70 dark:bg-slate-800/40" />
          ))}
        </div>
      ) : filteredTopics.length === 0 ? (
        <EmptyState
          icon={<BookOpen className="h-6 w-6" />}
          title="No confirmed topics yet"
          description="Only topics you confirm from uploaded study materials or add manually appear here. Start by uploading notes or adding a topic."
          action={
            <div className="flex gap-3">
              <Link to="/upload" className="memora-btn-primary">Upload Study Material</Link>
              <button onClick={openCreateModal} className="memora-btn-secondary">Add Manually</button>
            </div>
          }
        />
      ) : (
        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {filteredTopics.map((t) => (
            <div key={t.id} className="memora-card flex flex-col justify-between p-5">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <span
                    className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[11px] font-semibold"
                    style={{ backgroundColor: `${t.subject_color}18`, color: t.subject_color }}
                  >
                    {t.subject_name}
                  </span>
                  <RetentionBadge
                    retention={t.current_retention}
                    dataStatus={t.data_status}
                    uncertainty={t.retention_uncertainty}
                  />
                </div>

                <Link
                  to={`/topics/${t.id}`}
                  className="mt-3 block text-base font-semibold text-slate-900 hover:text-[#6558E8] dark:text-white"
                >
                  {t.name}
                </Link>
                <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
                  {t.description || "No description provided."}
                </p>

                {t.subtopics.length > 0 ? (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {t.subtopics.slice(0, 3).map((st) => (
                      <span
                        key={st.id}
                        className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                      >
                        {st.title}
                      </span>
                    ))}
                    {t.subtopics.length > 3 ? (
                      <span className="text-[11px] text-slate-400">+{t.subtopics.length - 3}</span>
                    ) : null}
                  </div>
                ) : null}
              </div>

              <div className="mt-5 border-t border-slate-100 pt-3.5 dark:border-slate-800">
                <div className="mb-3 flex items-center justify-between text-[11px] text-slate-500">
                  <span>Studied {new Date(t.learning_date).toLocaleDateString()}</span>
                  <span>
                    {t.latest_score !== null && t.latest_score !== undefined
                      ? `Latest: ${t.latest_score}%`
                      : "Unassessed"}
                  </span>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <button
                      onClick={() => navigate(`/assessments?topicId=${t.id}`)}
                      className="inline-flex items-center gap-1 rounded-lg bg-[#6558E8]/10 px-2.5 py-1.5 text-xs font-medium text-[#6558E8] hover:bg-[#6558E8]/20"
                    >
                      <ClipboardCheck className="h-3.5 w-3.5" />
                      {t.assessments_count === 0 ? "Baseline Quiz" : "Reassess"}
                    </button>
                    <button
                      onClick={() => handleMarkSession(t.id)}
                      title="Mark study session completed"
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5 text-[#16A37A]" /> Log Session
                    </button>
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      onClick={() => openEditModal(t)}
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                    </button>
                    <button
                      onClick={() => handleDelete(t.id)}
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-[#E35D6A]/10 hover:text-[#E35D6A]"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create / Edit Topic Modal */}
      {modalOpen ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs">
          <div className="memora-card w-full max-w-lg p-6 shadow-elevated">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-lg font-semibold">
                {editingTopic ? "Edit Topic" : "Add Topic Manually"}
              </h2>
              <button onClick={() => setModalOpen(false)} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleSaveTopic} className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-medium">Topic Name</label>
                <input
                  type="text"
                  required
                  value={formName}
                  onChange={(e) => setFormName(e.target.value)}
                  placeholder="e.g., Backpropagation & Chain Rule"
                  className="memora-input"
                />
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium">Subject</label>
                  <select
                    value={formSubjectId}
                    onChange={(e) => setFormSubjectId(e.target.value)}
                    className="memora-input"
                  >
                    <option value="">General</option>
                    {subjects.map((s) => (
                      <option key={s.id} value={s.id}>{s.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium">Date Studied</label>
                  <input
                    type="date"
                    required
                    value={formDate}
                    onChange={(e) => setFormDate(e.target.value)}
                    className="memora-input"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Description</label>
                <textarea
                  rows={2}
                  value={formDesc}
                  onChange={(e) => setFormDesc(e.target.value)}
                  placeholder="Brief summary of what you studied..."
                  className="memora-input"
                />
              </div>
              {!editingTopic ? (
                <>
                  <div>
                    <label className="mb-1 block text-xs font-medium">
                      Study Notes / Excerpt (for grounded quiz generation)
                    </label>
                    <textarea
                      rows={4}
                      value={formExcerpt}
                      onChange={(e) => setFormExcerpt(e.target.value)}
                      placeholder="Paste key definitions, formulas, or notes for this topic..."
                      className="memora-input"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium">
                      Subtopics (comma-separated)
                    </label>
                    <input
                      type="text"
                      value={formSubtopics}
                      onChange={(e) => setFormSubtopics(e.target.value)}
                      placeholder="e.g., Forward pass, Partial derivatives, Vanishing gradients"
                      className="memora-input"
                    />
                  </div>
                </>
              ) : null}
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setModalOpen(false)} className="memora-btn-secondary">
                  Cancel
                </button>
                <button type="submit" disabled={saving} className="memora-btn-primary">
                  {saving ? "Saving..." : editingTopic ? "Save Changes" : "Confirm & Add Topic"}
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}
    </AppLayout>
  );
};
