import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  CheckCircle2,
  CheckSquare,
  FileText,
  FileUp,
  Layers,
  Loader2,
  Square,
  Trash2,
} from "lucide-react";
import { apiRequest } from "../api/client";
import { AppLayout } from "../components/Layout";
import { PageHeader } from "../components/UI";
import { ExtractedTopicCandidate, StudyMaterial, Subject } from "../types";

export const UploadMaterialPage: React.FC = () => {
  const navigate = useNavigate();
  const [materials, setMaterials] = useState<StudyMaterial[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [uploadMode, setUploadMode] = useState<"file" | "notes">("file");

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [subjectId, setSubjectId] = useState<string>("");
  const [notesContent, setNotesContent] = useState("");
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Active material awaiting student topic confirmation
  const [activeMaterial, setActiveMaterial] = useState<StudyMaterial | null>(null);
  const [selectedMap, setSelectedMap] = useState<Record<string, boolean>>({});
  const [dateMap, setDateMap] = useState<Record<string, string>>({});
  const [confirming, setConfirming] = useState(false);
  const [confirmSuccess, setConfirmSuccess] = useState<string | null>(null);

  const loadMaterials = async () => {
    const [mData, sData] = await Promise.all([
      apiRequest<StudyMaterial[]>("/api/materials"),
      apiRequest<Subject[]>("/api/subjects"),
    ]);
    setMaterials(mData);
    setSubjects(sData);
    if (!subjectId && sData.length > 0) {
      setSubjectId(String(sData[0].id));
    }
  };

  useEffect(() => {
    loadMaterials().catch(() => {});
  }, []);

  const prepareConfirmation = (mat: StudyMaterial) => {
    setActiveMaterial(mat);
    const today = new Date().toISOString().slice(0, 10);
    const sel: Record<string, boolean> = {};
    const dts: Record<string, string> = {};
    mat.extracted_topics.forEach((t) => {
      sel[t.temp_id] = false; // IMPORTANT: Never auto-assume the student studied everything
      dts[t.temp_id] = today;
    });
    setSelectedMap(sel);
    setDateMap(dts);
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setConfirmSuccess(null);
    setUploading(true);
    try {
      let mat: StudyMaterial;
      if (uploadMode === "file") {
        if (!selectedFile) {
          throw new Error("Please select a PDF, PPT/PPTX, DOCX, or TXT file.");
        }
        const fd = new FormData();
        fd.append("file", selectedFile);
        if (title.trim()) fd.append("title", title.trim());
        if (subjectId) fd.append("subject_id", subjectId);
        mat = await apiRequest<StudyMaterial>("/api/materials/upload", {
          method: "POST",
          body: fd,
        });
      } else {
        mat = await apiRequest<StudyMaterial>("/api/materials/notes", {
          method: "POST",
          body: JSON.stringify({
            title: title.trim() || "Study Notes",
            content: notesContent,
            subject_id: subjectId ? Number(subjectId) : null,
          }),
        });
      }

      setSelectedFile(null);
      setTitle("");
      setNotesContent("");
      await loadMaterials();
      prepareConfirmation(mat);
    } catch (err: any) {
      setError(err.message || "Failed to process study material");
    } finally {
      setUploading(false);
    }
  };

  const handleConfirmTopics = async () => {
    if (!activeMaterial) return;
    const chosen: ExtractedTopicCandidate[] = activeMaterial.extracted_topics.filter(
      (t) => selectedMap[t.temp_id]
    );
    if (chosen.length === 0) {
      setError("Select at least one topic that you actually studied.");
      return;
    }

    setError(null);
    setConfirming(true);
    try {
      const res = await apiRequest<{ confirmed_count: number }>(`/api/materials/${activeMaterial.id}/confirm-topics`, {
        method: "POST",
        body: JSON.stringify({
          topics: chosen.map((t) => ({
            name: t.name,
            description: t.description,
            source_excerpt: t.source_excerpt,
            subtopics: t.subtopics,
            learning_date: `${dateMap[t.temp_id] || new Date().toISOString().slice(0, 10)}T12:00:00Z`,
            subject_id: activeMaterial.subject_id || (subjectId ? Number(subjectId) : null),
          })),
        }),
      });
      setConfirmSuccess(
        `Saved ${res.confirmed_count} confirmed topic(s) to your learning history. Unselected topics were excluded.`
      );
      setActiveMaterial(null);
      await loadMaterials();
    } catch (err: any) {
      setError(err.message || "Failed to confirm topics");
    } finally {
      setConfirming(false);
    }
  };

  const handleDeleteMaterial = async (id: number) => {
    await apiRequest(`/api/materials/${id}`, { method: "DELETE" });
    if (activeMaterial?.id === id) setActiveMaterial(null);
    setMaterials((prev) => prev.filter((m) => m.id !== id));
  };

  return (
    <AppLayout>
      <PageHeader
        title="Upload Study Material"
        subtitle="Upload PDFs, slides, Word docs, or notes. Select ONLY the topics you actually studied."
      />

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Upload Pipeline Form */}
        <div className="memora-card p-6 lg:col-span-5">
          <div className="mb-4 grid grid-cols-2 rounded-xl bg-slate-100 p-1 text-xs font-medium dark:bg-slate-800">
            <button
              type="button"
              onClick={() => setUploadMode("file")}
              className={`rounded-lg py-2 transition ${
                uploadMode === "file" ? "bg-white text-slate-900 shadow-xs dark:bg-slate-700 dark:text-white" : "text-slate-500"
              }`}
            >
              Upload File (PDF/PPTX/DOCX/TXT)
            </button>
            <button
              type="button"
              onClick={() => setUploadMode("notes")}
              className={`rounded-lg py-2 transition ${
                uploadMode === "notes" ? "bg-white text-slate-900 shadow-xs dark:bg-slate-700 dark:text-white" : "text-slate-500"
              }`}
            >
              Paste Study Notes
            </button>
          </div>

          {error ? (
            <div className="mb-4 rounded-xl border border-[#E35D6A]/30 bg-[#E35D6A]/10 px-3.5 py-2.5 text-xs font-medium text-[#E35D6A]">
              {error}
            </div>
          ) : null}

          {confirmSuccess ? (
            <div className="mb-4 rounded-xl border border-[#16A37A]/30 bg-[#16A37A]/10 px-3.5 py-3 text-xs font-medium text-[#16A37A]">
              <p>{confirmSuccess}</p>
              <button
                type="button"
                onClick={() => navigate("/assessments")}
                className="mt-2 font-semibold underline"
              >
                Take Baseline Assessment Now →
              </button>
            </div>
          ) : null}

          <form onSubmit={handleUpload} className="space-y-4">
            <div>
              <label className="mb-1 block text-xs font-medium">Material Title</label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Week 4 Neural Networks Lecture"
                className="memora-input"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium">Subject</label>
              <select
                value={subjectId}
                onChange={(e) => setSubjectId(e.target.value)}
                className="memora-input"
              >
                <option value="">General</option>
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </div>

            {uploadMode === "file" ? (
              <div>
                <label className="mb-1.5 block text-xs font-medium">Study File</label>
                <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-200 bg-slate-50/70 px-4 py-8 text-center transition hover:border-[#6558E8]/60 dark:border-slate-700 dark:bg-slate-800/40">
                  <FileUp className="mb-2 h-7 w-7 text-[#6558E8]" />
                  <span className="text-sm font-medium text-slate-700 dark:text-slate-200">
                    {selectedFile ? selectedFile.name : "Choose PDF, PPT, PPTX, DOCX, or TXT"}
                  </span>
                  <span className="mt-1 text-xs text-slate-400">
                    Text, chapters, headings &amp; subtopics will be extracted automatically
                  </span>
                  <input
                    type="file"
                    accept=".pdf,.ppt,.pptx,.docx,.doc,.txt,.md"
                    onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                    className="hidden"
                  />
                </label>
              </div>
            ) : (
              <div>
                <label className="mb-1 block text-xs font-medium">Study Notes Content</label>
                <textarea
                  rows={8}
                  required
                  value={notesContent}
                  onChange={(e) => setNotesContent(e.target.value)}
                  placeholder="Paste headings and study notes here (use # Headings or numbered sections for best topic detection)..."
                  className="memora-input"
                />
              </div>
            )}

            <button type="submit" disabled={uploading} className="memora-btn-primary w-full py-2.5">
              {uploading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Extracting Topics &amp; Structure...
                </>
              ) : (
                <>
                  <Layers className="h-4 w-4" /> Process &amp; Extract Topics
                </>
              )}
            </button>
          </form>
        </div>

        {/* Step 2: Topic Confirmation OR Uploaded Materials List */}
        <div className="space-y-6 lg:col-span-7">
          {activeMaterial ? (
            <div className="memora-card border-[#6558E8]/40 p-6 shadow-elevated">
              <div className="mb-4 flex items-start justify-between gap-3">
                <div>
                  <span className="rounded-full bg-[#6558E8]/10 px-2.5 py-1 text-[11px] font-semibold text-[#6558E8]">
                    Step 2 — Confirm Studied Topics
                  </span>
                  <h2 className="mt-2 text-lg font-semibold">{activeMaterial.title}</h2>
                  <p className="text-xs text-slate-500">
                    MEMORA AI extracted {activeMaterial.extracted_topics.length} topic(s). Check ONLY the ones you actually studied and set when you studied each.
                  </p>
                </div>
                <button
                  onClick={() => setActiveMaterial(null)}
                  className="text-xs text-slate-400 hover:text-slate-700"
                >
                  Close
                </button>
              </div>

              <div className="max-h-[420px] space-y-3 overflow-y-auto pr-1">
                {activeMaterial.extracted_topics.map((topic) => {
                  const checked = !!selectedMap[topic.temp_id];
                  return (
                    <div
                      key={topic.temp_id}
                      className={`rounded-xl border p-4 transition ${
                        checked
                          ? "border-[#6558E8] bg-[#6558E8]/5 dark:bg-[#6558E8]/10"
                          : "border-slate-200 dark:border-slate-800"
                      }`}
                    >
                      <div className="flex items-start gap-3">
                        <button
                          type="button"
                          onClick={() =>
                            setSelectedMap((prev) => ({ ...prev, [topic.temp_id]: !prev[topic.temp_id] }))
                          }
                          className="mt-0.5 text-[#6558E8]"
                        >
                          {checked ? <CheckSquare className="h-5 w-5" /> : <Square className="h-5 w-5 text-slate-400" />}
                        </button>
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <h3 className="text-sm font-semibold">{topic.name}</h3>
                            <span className="text-[11px] text-slate-400">{topic.chapter_or_source}</span>
                          </div>
                          <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{topic.description}</p>
                          {topic.subtopics.length > 0 ? (
                            <div className="mt-2 flex flex-wrap gap-1.5">
                              {topic.subtopics.map((st, idx) => (
                                <span
                                  key={idx}
                                  className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                                >
                                  {st}
                                </span>
                              ))}
                            </div>
                          ) : null}

                          {checked ? (
                            <div className="mt-3 flex items-center gap-2">
                              <label className="text-[11px] font-medium text-slate-600 dark:text-slate-300">
                                When did you study this topic?
                              </label>
                              <input
                                type="date"
                                value={dateMap[topic.temp_id] || ""}
                                onChange={(e) =>
                                  setDateMap((prev) => ({ ...prev, [topic.temp_id]: e.target.value }))
                                }
                                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs dark:border-slate-700 dark:bg-slate-800"
                              />
                            </div>
                          ) : null}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4 dark:border-slate-800">
                <span className="text-xs text-slate-500">
                  {Object.values(selectedMap).filter(Boolean).length} of {activeMaterial.extracted_topics.length} selected
                </span>
                <button
                  type="button"
                  disabled={confirming}
                  onClick={handleConfirmTopics}
                  className="memora-btn-primary"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {confirming ? "Saving..." : "Confirm Selected Topics"}
                </button>
              </div>
            </div>
          ) : null}

          {/* Uploaded Documents History */}
          <div className="memora-card p-6">
            <h2 className="mb-4 text-base font-semibold">Uploaded Study Materials</h2>
            {materials.length === 0 ? (
              <p className="text-xs text-slate-500">
                No documents uploaded yet. Upload a file or paste notes on the left to extract topics.
              </p>
            ) : (
              <div className="space-y-3">
                {materials.map((m) => (
                  <div
                    key={m.id}
                    className="rounded-xl border border-slate-100 p-4 dark:border-slate-800"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-start gap-3">
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#6558E8]/10 text-[#6558E8]">
                          <FileText className="h-4 w-4" />
                        </div>
                        <div>
                          <p className="text-sm font-semibold">{m.title}</p>
                          <p className="text-xs text-slate-500">
                            {m.file_name} ({m.file_type.toUpperCase()}) · Uploaded{" "}
                            {new Date(m.uploaded_at).toLocaleDateString()}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center gap-2">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium capitalize ${
                            m.processing_status === "confirmed"
                              ? "bg-[#16A37A]/12 text-[#16A37A]"
                              : m.processing_status === "failed"
                              ? "bg-[#E35D6A]/12 text-[#E35D6A]"
                              : "bg-[#E8A23A]/15 text-[#b77715]"
                          }`}
                        >
                          {m.processing_status}
                        </span>
                        <button
                          onClick={() => handleDeleteMaterial(m.id)}
                          className="rounded-lg p-1 text-slate-400 hover:text-[#E35D6A]"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>

                    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5 text-xs dark:border-slate-800">
                      <div className="flex flex-wrap gap-3 text-slate-500">
                        <span>Extracted: {m.extracted_topics.length} topics</span>
                        <span>Confirmed: {m.selected_topics.length} topics</span>
                      </div>
                      <button
                        onClick={() => prepareConfirmation(m)}
                        className="font-medium text-[#6558E8] hover:underline"
                      >
                        {m.selected_topics.length > 0 ? "Select more topics" : "Select studied topics →"}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </AppLayout>
  );
};
