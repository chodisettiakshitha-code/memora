import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { BrainCircuit, Check, Plus, Sparkles } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { User } from "../types";

const PRESET_SUBJECTS = [
  { name: "Machine Learning", color: "#6558E8" },
  { name: "Data Structures & Algorithms", color: "#16A37A" },
  { name: "Operating Systems", color: "#E8A23A" },
  { name: "Database Systems", color: "#8B9CF6" },
  { name: "Computer Networks", color: "#E35D6A" },
  { name: "Linear Algebra & Calculus", color: "#0EA5E9" },
  { name: "Biology & Genetics", color: "#10B981" },
  { name: "Physics & Mechanics", color: "#F59E0B" },
];

export const OnboardingPage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [educationLevel, setEducationLevel] = useState("Undergraduate");
  const [courseBranch, setCourseBranch] = useState("");
  const [learningGoals, setLearningGoals] = useState("");
  const [selectedSubjects, setSelectedSubjects] = useState<{ name: string; color: string }[]>([
    PRESET_SUBJECTS[0],
    PRESET_SUBJECTS[1],
  ]);
  const [customSubject, setCustomSubject] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const toggleSubject = (subj: { name: string; color: string }) => {
    setSelectedSubjects((prev) =>
      prev.some((s) => s.name === subj.name)
        ? prev.filter((s) => s.name !== subj.name)
        : [...prev, subj]
    );
  };

  const addCustomSubject = () => {
    const trimmed = customSubject.trim();
    if (!trimmed) return;
    if (!selectedSubjects.some((s) => s.name.toLowerCase() === trimmed.toLowerCase())) {
      setSelectedSubjects((prev) => [...prev, { name: trimmed, color: "#6558E8" }]);
    }
    setCustomSubject("");
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedSubjects.length === 0) {
      setError("Please select or add at least one subject.");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      await apiRequest<User>("/api/onboarding", {
        method: "POST",
        body: JSON.stringify({
          full_name: fullName,
          education_level: educationLevel,
          course_branch: courseBranch,
          learning_goals: learningGoals,
          subjects: selectedSubjects,
        }),
      });
      await refreshUser();
      navigate("/dashboard");
    } catch (err: any) {
      setError(err.message || "Failed to save onboarding details");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC] px-4 py-12 dark:bg-[#0B0F19]">
      <div className="mx-auto max-w-2xl">
        <div className="mb-8 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#6558E8] text-white">
            <BrainCircuit className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              Personalize Your MEMORA AI Workspace
            </h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Tell us about your studies so we can structure your subjects and decay predictions.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="memora-card space-y-6 p-7 shadow-elevated">
          {error ? (
            <div className="rounded-xl border border-[#E35D6A]/30 bg-[#E35D6A]/10 px-4 py-2.5 text-xs font-medium text-[#E35D6A]">
              {error}
            </div>
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Student Name
              </label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Your full name"
                className="memora-input"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Education Level
              </label>
              <select
                value={educationLevel}
                onChange={(e) => setEducationLevel(e.target.value)}
                className="memora-input"
              >
                <option value="High School">High School</option>
                <option value="Undergraduate">Undergraduate</option>
                <option value="Graduate / Masters">Graduate / Masters</option>
                <option value="Doctoral / Research">Doctoral / Research</option>
                <option value="Competitive Exam Prep">Competitive Exam Prep</option>
                <option value="Professional Upskilling">Professional Upskilling</option>
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300">
              Course or Branch
            </label>
            <input
              type="text"
              required
              value={courseBranch}
              onChange={(e) => setCourseBranch(e.target.value)}
              placeholder="e.g., B.Tech Computer Science, Pre-Med, MBA Finance"
              className="memora-input"
            />
          </div>

          <div>
            <label className="mb-2 block text-xs font-medium text-slate-700 dark:text-slate-300">
              Select Your Subjects
            </label>
            <div className="flex flex-wrap gap-2">
              {PRESET_SUBJECTS.map((subj) => {
                const active = selectedSubjects.some((s) => s.name === subj.name);
                return (
                  <button
                    key={subj.name}
                    type="button"
                    onClick={() => toggleSubject(subj)}
                    className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium transition ${
                      active
                        ? "border-[#6558E8] bg-[#6558E8]/10 text-[#6558E8] dark:text-[#8B9CF6]"
                        : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                    }`}
                  >
                    {active ? <Check className="h-3.5 w-3.5" /> : null}
                    {subj.name}
                  </button>
                );
              })}
              {selectedSubjects
                .filter((s) => !PRESET_SUBJECTS.some((p) => p.name === s.name))
                .map((custom) => (
                  <button
                    key={custom.name}
                    type="button"
                    onClick={() => toggleSubject(custom)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-[#6558E8] bg-[#6558E8]/10 px-3 py-2 text-xs font-medium text-[#6558E8]"
                  >
                    <Check className="h-3.5 w-3.5" />
                    {custom.name}
                  </button>
                ))}
            </div>

            <div className="mt-3 flex gap-2">
              <input
                type="text"
                value={customSubject}
                onChange={(e) => setCustomSubject(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    addCustomSubject();
                  }
                }}
                placeholder="Add another subject..."
                className="memora-input"
              />
              <button type="button" onClick={addCustomSubject} className="memora-btn-secondary shrink-0">
                <Plus className="h-4 w-4" /> Add
              </button>
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300">
              Learning Goals
            </label>
            <textarea
              rows={3}
              required
              value={learningGoals}
              onChange={(e) => setLearningGoals(e.target.value)}
              placeholder="e.g., Retain 85%+ of my core CS subjects ahead of semester finals without last-minute cramming."
              className="memora-input"
            />
          </div>

          <button type="submit" disabled={submitting} className="memora-btn-primary w-full py-3">
            <Sparkles className="h-4 w-4" />
            {submitting ? "Creating your personalized dashboard..." : "Create Personalized Dashboard"}
          </button>
        </form>
      </div>
    </div>
  );
};
