import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CheckCircle2, LogOut, Moon, Plus, Sun, Trash2 } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { AppLayout } from "../components/Layout";
import { PageHeader } from "../components/UI";
import { Subject } from "../types";

export const SettingsPage: React.FC = () => {
  const { user, theme, setTheme, refreshUser, logout } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [educationLevel, setEducationLevel] = useState(user?.education_level || "");
  const [courseBranch, setCourseBranch] = useState(user?.course_branch || "");
  const [learningGoals, setLearningGoals] = useState(user?.learning_goals || "");
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [newSubject, setNewSubject] = useState("");
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<Subject[]>("/api/subjects").then(setSubjects).catch(() => {});
  }, []);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavedMsg(null);
    await apiRequest("/api/auth/profile", {
      method: "PUT",
      body: JSON.stringify({
        full_name: fullName,
        education_level: educationLevel,
        course_branch: courseBranch,
        learning_goals: learningGoals,
      }),
    });
    await refreshUser();
    setSavedMsg("Profile settings updated.");
  };

  const handleAddSubject = async () => {
    if (!newSubject.trim()) return;
    const created = await apiRequest<Subject>("/api/subjects", {
      method: "POST",
      body: JSON.stringify({ name: newSubject.trim(), color: "#6558E8" }),
    });
    setSubjects((prev) => [...prev, created]);
    setNewSubject("");
  };

  const handleDeleteSubject = async (id: number) => {
    await apiRequest(`/api/subjects/${id}`, { method: "DELETE" });
    setSubjects((prev) => prev.filter((s) => s.id !== id));
  };

  const handleSignOut = async () => {
    await logout();
    navigate("/");
  };

  return (
    <AppLayout>
      <PageHeader
        title="Profile & Settings"
        subtitle="Manage your student profile, subjects, appearance, and account session."
      />

      <div className="grid gap-6 lg:grid-cols-12">
        <form onSubmit={handleSaveProfile} className="memora-card space-y-4 p-6 lg:col-span-7">
          <h2 className="text-base font-semibold">Student Profile</h2>
          {savedMsg ? (
            <div className="flex items-center gap-2 rounded-xl border border-[#16A37A]/30 bg-[#16A37A]/10 px-3.5 py-2 text-xs font-medium text-[#16A37A]">
              <CheckCircle2 className="h-4 w-4" /> {savedMsg}
            </div>
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium">Full Name</label>
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="memora-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Email</label>
              <input type="email" disabled value={user?.email || ""} className="memora-input opacity-60" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Education Level</label>
              <input
                type="text"
                value={educationLevel}
                onChange={(e) => setEducationLevel(e.target.value)}
                className="memora-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Course / Branch</label>
              <input
                type="text"
                value={courseBranch}
                onChange={(e) => setCourseBranch(e.target.value)}
                className="memora-input"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium">Learning Goals</label>
            <textarea
              rows={3}
              value={learningGoals}
              onChange={(e) => setLearningGoals(e.target.value)}
              className="memora-input"
            />
          </div>

          <button type="submit" className="memora-btn-primary">
            Save Profile
          </button>
        </form>

        <div className="space-y-6 lg:col-span-5">
          {/* Theme */}
          <div className="memora-card p-6">
            <h2 className="mb-3 text-base font-semibold">Appearance</h2>
            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => setTheme("light")}
                className={`flex items-center justify-center gap-2 rounded-xl border py-3 text-xs font-medium transition ${
                  theme === "light"
                    ? "border-[#6558E8] bg-[#6558E8]/10 text-[#6558E8]"
                    : "border-slate-200 dark:border-slate-700"
                }`}
              >
                <Sun className="h-4 w-4" /> Light Mode
              </button>
              <button
                type="button"
                onClick={() => setTheme("dark")}
                className={`flex items-center justify-center gap-2 rounded-xl border py-3 text-xs font-medium transition ${
                  theme === "dark"
                    ? "border-[#6558E8] bg-[#6558E8]/15 text-[#8B9CF6]"
                    : "border-slate-200 dark:border-slate-700"
                }`}
              >
                <Moon className="h-4 w-4" /> Dark Mode
              </button>
            </div>
          </div>

          {/* Subjects */}
          <div className="memora-card p-6">
            <h2 className="mb-3 text-base font-semibold">Your Subjects</h2>
            <div className="mb-3 flex gap-2">
              <input
                type="text"
                value={newSubject}
                onChange={(e) => setNewSubject(e.target.value)}
                placeholder="Add new subject..."
                className="memora-input"
              />
              <button type="button" onClick={handleAddSubject} className="memora-btn-secondary shrink-0">
                <Plus className="h-4 w-4" />
              </button>
            </div>
            <div className="space-y-2">
              {subjects.map((s) => (
                <div
                  key={s.id}
                  className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2 text-xs dark:border-slate-800"
                >
                  <span className="font-medium">{s.name}</span>
                  <button
                    onClick={() => handleDeleteSubject(s.id)}
                    className="text-slate-400 hover:text-[#E35D6A]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="memora-card p-6">
            <h2 className="mb-2 text-base font-semibold">Session</h2>
            <p className="mb-4 text-xs text-slate-500">
              Your learning records, assessments, and uploaded files are private to your account.
            </p>
            <button onClick={handleSignOut} className="memora-btn-secondary w-full text-[#E35D6A]">
              <LogOut className="h-4 w-4" /> Sign Out
            </button>
          </div>
        </div>
      </div>
    </AppLayout>
  );
};
