import React, { useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  BarChart3,
  BookOpen,
  BrainCircuit,
  CalendarClock,
  CheckCircle2,
  FileUp,
  Layers,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
  Target,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

export const LandingPage: React.FC = () => {
  const { user, theme, toggleTheme } = useAuth();
  const [heroTab, setHeroTab] = useState<"decay" | "graph" | "xai">("decay");

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-slate-900 dark:bg-[#0B0F19] dark:text-slate-100">
      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200/70 bg-white/85 backdrop-blur-md dark:border-slate-800 dark:bg-slate-900/85">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#6558E8] text-white">
              <BrainCircuit className="h-4 w-4" />
            </div>
            <span className="text-base font-semibold tracking-tight">
              MEMORA <span className="text-[#6558E8]">AI</span>
            </span>
          </Link>

          <nav className="hidden items-center gap-7 text-sm font-medium text-slate-600 md:flex dark:text-slate-300">
            <a href="#how-it-works" className="hover:text-[#6558E8]">How It Works</a>
            <a href="#features" className="hover:text-[#6558E8]">Features</a>
            <a href="#decay-prediction" className="hover:text-[#6558E8]">Decay Prediction</a>
            <a href="#why-memora" className="hover:text-[#6558E8]">Why MEMORA AI</a>
          </nav>

          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              className="rounded-xl p-2 text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800"
              aria-label="Toggle theme"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            {user ? (
              <Link to="/dashboard" className="memora-btn-primary">
                Open Dashboard <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link to="/auth" className="memora-btn-secondary hidden sm:inline-flex">
                  Sign In
                </Link>
                <Link to="/auth?mode=register" className="memora-btn-primary">
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-200/60 dark:border-slate-800/80">
        <div className="memora-dot-grid pointer-events-none absolute inset-0 opacity-60 [mask-image:radial-gradient(ellipse_at_center,black_40%,transparent_80%)]" />
        <div className="relative mx-auto max-w-6xl px-4 pb-20 pt-16 sm:px-6 sm:pt-24">
        <div className="grid items-center gap-12 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-[#6558E8]/25 bg-[#6558E8]/8 px-3.5 py-1.5 text-xs font-semibold text-[#6558E8] dark:text-[#8B9CF6]">
              <Sparkles className="h-3.5 w-3.5" />
              Intelligent Knowledge Decay Prediction & Adaptive Learning
            </div>
            <h1 className="text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl lg:text-[3.4rem] lg:leading-[1.12] dark:text-white">
              MEMORA AI
              <span className="mt-2 block text-[#6558E8]">Learn Today. Remember Tomorrow.</span>
            </h1>
            <p className="mt-5 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg dark:text-slate-300">
              An intelligent learning platform that understands your learning patterns, measures knowledge
              retention, and predicts what you might forget.
            </p>
            <p className="mt-3 text-sm font-medium text-slate-500 dark:text-slate-400">
              &ldquo;Don&apos;t just measure what students learn. Measure what they remember and predict what they may forget.&rdquo;
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3.5">
              <Link to={user ? "/dashboard" : "/auth?mode=register"} className="memora-btn-primary px-6 py-3 text-sm">
                Get Started <ArrowRight className="h-4 w-4" />
              </Link>
              <a href="#features" className="memora-btn-secondary px-6 py-3 text-sm">
                Explore Features
              </a>
            </div>

            <div className="mt-10 grid grid-cols-3 gap-4 border-t border-slate-200/80 pt-6 dark:border-slate-800">
              <div>
                <p className="text-xs font-medium text-slate-500">Prediction Engine</p>
                <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-white">ML + Ebbinghaus + BKT</p>
              </div>
              <div>
                <p className="text-xs font-medium text-slate-500">Document Grounded</p>
                <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-white">PDF, PPTX, DOCX, Notes</p>
              </div>
              <div>
                <p className="text-xs font-medium text-slate-500">Revision Timing</p>
                <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-white">Adaptive Spaced Recall</p>
              </div>
            </div>
          </div>

          {/* Interactive EdTech Intelligence Showcase Card */}
          <div className="lg:col-span-5">
            <div className="memora-card p-6 shadow-elevated">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3.5 dark:border-slate-800">
                <div>
                  <p className="text-[11px] font-medium uppercase tracking-wider text-slate-400">MEMORA Intelligence</p>
                  <p className="text-sm font-semibold text-slate-900 dark:text-white">
                    {heroTab === "decay" ? "Memory Stability Curve" : heroTab === "graph" ? "Concept Dependency Graph" : "Explainable Risk (XAI)"}
                  </p>
                </div>
                <div className="flex rounded-xl bg-slate-100 p-0.5 text-[11px] font-medium dark:bg-slate-800">
                  {[
                    { k: "decay", label: "Decay" },
                    { k: "graph", label: "Graph" },
                    { k: "xai", label: "XAI" },
                  ].map((t) => (
                    <button
                      key={t.k}
                      type="button"
                      onClick={() => setHeroTab(t.k as "decay" | "graph" | "xai")}
                      className={`rounded-lg px-2.5 py-1 transition ${
                        heroTab === t.k
                          ? "bg-white text-[#6558E8] shadow-xs dark:bg-slate-700 dark:text-white"
                          : "text-slate-500 hover:text-slate-800 dark:text-slate-400"
                      }`}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>
              </div>

              {heroTab === "decay" ? (
                <div className="my-5 rounded-xl bg-slate-50/80 p-4 dark:bg-slate-800/40">
                  <svg viewBox="0 0 360 175" className="w-full overflow-visible">
                    <defs>
                      <linearGradient id="memoraArea" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#6558E8" stopOpacity="0.22" />
                        <stop offset="100%" stopColor="#6558E8" stopOpacity="0" />
                      </linearGradient>
                    </defs>
                    {[30, 70, 110, 150].map((y) => (
                      <line
                        key={y}
                        x1="30"
                        y1={y}
                        x2="345"
                        y2={y}
                        stroke="currentColor"
                        className="text-slate-200 dark:text-slate-700"
                        strokeDasharray="3 3"
                      />
                    ))}
                    <path
                      d="M 35 35 Q 110 115, 340 146"
                      fill="none"
                      stroke="#E35D6A"
                      strokeWidth="2"
                      strokeDasharray="5 4"
                    />
                    <path
                      d="M 35 35 Q 85 75, 130 82 L 132 42 Q 195 66, 240 72 L 242 38 Q 295 50, 340 56 L 340 150 L 35 150 Z"
                      fill="url(#memoraArea)"
                    />
                    <path
                      d="M 35 35 Q 85 75, 130 82 L 132 42 Q 195 66, 240 72 L 242 38 Q 295 50, 340 56"
                      fill="none"
                      stroke="#6558E8"
                      strokeWidth="2.8"
                      strokeLinecap="round"
                    />
                    <circle cx="132" cy="42" r="5" fill="#16A37A" />
                    <circle cx="242" cy="38" r="5" fill="#16A37A" />
                    <text x="115" y="28" className="fill-slate-600 text-[10px] font-medium dark:fill-slate-300">Rev #1</text>
                    <text x="225" y="24" className="fill-slate-600 text-[10px] font-medium dark:fill-slate-300">Rev #2</text>
                    <text x="220" y="138" className="fill-[#E35D6A] text-[10px] font-medium">Without Revision</text>
                  </svg>
                </div>
              ) : heroTab === "graph" ? (
                <div className="my-5 rounded-xl bg-slate-50/80 p-4 dark:bg-slate-800/40">
                  <svg viewBox="0 0 360 175" className="w-full">
                    <path d="M 105 55 C 145 55, 145 55, 185 55" stroke="#E35D6A" strokeWidth="2.2" fill="none" />
                    <path d="M 105 55 C 145 55, 145 120, 185 120" stroke="#E35D6A" strokeWidth="2" strokeDasharray="4 3" fill="none" />
                    <path d="M 275 55 C 295 55, 295 88, 315 88" stroke="#6558E8" strokeWidth="1.8" fill="none" />
                    <rect x="12" y="32" width="95" height="46" rx="10" fill="currentColor" className="text-white dark:text-slate-900" stroke="#E35D6A" strokeWidth="2" />
                    <text x="22" y="52" className="fill-slate-900 text-[10px] font-semibold dark:fill-white">Functions</text>
                    <text x="22" y="67" className="fill-[#E35D6A] text-[9px] font-medium">58% · Weak root</text>
                    <rect x="185" y="32" width="95" height="46" rx="10" fill="currentColor" className="text-white dark:text-slate-900" stroke="#E8A23A" strokeWidth="2" />
                    <text x="195" y="52" className="fill-slate-900 text-[10px] font-semibold dark:fill-white">Recursion</text>
                    <text x="195" y="67" className="fill-[#E8A23A] text-[9px] font-medium">Reassess needed</text>
                    <rect x="185" y="98" width="95" height="46" rx="10" fill="currentColor" className="text-white dark:text-slate-900" stroke="#16A37A" strokeWidth="2" />
                    <text x="195" y="118" className="fill-slate-900 text-[10px] font-semibold dark:fill-white">OOP Methods</text>
                    <text x="195" y="133" className="fill-[#16A37A] text-[9px] font-medium">79% retained</text>
                  </svg>
                </div>
              ) : (
                <div className="my-5 space-y-2.5 rounded-xl bg-slate-50/80 p-4 text-xs dark:bg-slate-800/40">
                  <div className="flex items-center justify-between">
                    <span className="rounded-full bg-[#E35D6A]/15 px-2.5 py-0.5 font-semibold text-[#E35D6A]">High Risk · 61/100</span>
                    <span className="text-slate-500">Confidence: 82% (±7%)</span>
                  </div>
                  <p className="text-slate-700 dark:text-slate-200">
                    <strong>Why:</strong> 9 days elapsed since last revision; recall dropped from 84% → 62%.
                  </p>
                  <div className="grid grid-cols-2 gap-2 pt-1">
                    <div className="rounded-lg bg-white px-2.5 py-1.5 dark:bg-slate-900">
                      <span className="text-[10px] text-slate-400">Measured Quiz</span>
                      <p className="font-semibold">62%</p>
                    </div>
                    <div className="rounded-lg bg-white px-2.5 py-1.5 dark:bg-slate-900">
                      <span className="text-[10px] text-slate-400">5-Day Forecast</span>
                      <p className="font-semibold text-[#E35D6A]">~49% (±7%)</p>
                    </div>
                  </div>
                </div>
              )}

              <div className="space-y-2.5 text-xs">
                <div className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2 dark:border-slate-800">
                  <span className="font-medium text-slate-700 dark:text-slate-200">Gradient Descent &amp; Optimization</span>
                  <span className="font-semibold text-[#16A37A]">~88% retained</span>
                </div>
                <div className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2 dark:border-slate-800">
                  <span className="font-medium text-slate-700 dark:text-slate-200">Dijkstra Shortest Path</span>
                  <span className="font-semibold text-[#E35D6A]">~52% — Revise Today</span>
                </div>
              </div>
            </div>
          </div>
        </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="border-t border-slate-200/70 bg-white py-20 dark:border-slate-800 dark:bg-slate-900/50">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#6558E8]">How It Works</p>
            <h2 className="mt-2 text-3xl font-bold tracking-tight">From raw study notes to scientific recall scheduling</h2>
          </div>

          <div className="mt-12 grid gap-6 md:grid-cols-4">
            {[
              {
                step: "01",
                icon: FileUp,
                title: "Upload & Confirm Topics",
                desc: "Upload PDFs, PPTX slides, DOCX, or notes. MEMORA extracts chapters and lets you select only what you actually studied.",
              },
              {
                step: "02",
                icon: Target,
                title: "Baseline Assessment",
                desc: "Take a document-grounded diagnostic quiz (MCQ, short answer, conceptual, coding) to measure initial understanding.",
              },
              {
                step: "03",
                icon: Activity,
                title: "ML Decay Prediction",
                desc: "Our Scikit-learn + Ebbinghaus + BKT engine estimates current retention, uncertainty bounds, and future score drop.",
              },
              {
                step: "04",
                icon: CalendarClock,
                title: "Adaptive Revision",
                desc: "Get prioritized daily revisions right before forgetting accelerates, then reassess to update your personal decay model.",
              },
            ].map((item) => (
              <div key={item.step} className="memora-card-hover p-6">
                <div className="flex items-center justify-between">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#6558E8]/10 text-[#6558E8]">
                    <item.icon className="h-5 w-5" />
                  </div>
                  <span className="text-xs font-semibold text-slate-400">{item.step}</span>
                </div>
                <h3 className="mt-4 text-base font-semibold">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-500 dark:text-slate-400">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Key Features */}
      <section id="features" className="py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#6558E8]">Key Features</p>
            <h2 className="mt-2 text-3xl font-bold tracking-tight">Built for serious retention, not vanity streaks</h2>
          </div>

          <div className="mt-12 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {[
              {
                icon: Layers,
                title: "Selective Topic Confirmation",
                desc: "Never assume you studied an entire 80-page PDF. Pick exact chapters and log the real date you studied each topic.",
              },
              {
                icon: BrainCircuit,
                title: "Hybrid ML Decay Engine",
                desc: "Gradient Boosting & Random Forest regressors paired with Bayesian Knowledge Tracing and forgetting curves.",
              },
              {
                icon: BookOpen,
                title: "Material-Grounded Quizzes",
                desc: "Questions are generated strictly from your uploaded content with rotating variations so quizzes never grow stale.",
              },
              {
                icon: BarChart3,
                title: "Retention Analytics & Heatmaps",
                desc: "Track subject-wise retention, decay trajectories, strong vs weak concepts, and revision effectiveness.",
              },
              {
                icon: CalendarClock,
                title: "Dynamic Revision Planner",
                desc: "Schedules adapt individually after every assessment and revision session — never a fixed one-size-fits-all calendar.",
              },
              {
                icon: Sparkles,
                title: "Grounded AI Study Assistant",
                desc: "Summarize topics, generate flashcards, and ask questions directly cited against your uploaded materials.",
              },
            ].map((f) => (
              <div key={f.title} className="memora-card-hover p-6">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#6558E8]/10 text-[#6558E8]">
                  <f.icon className="h-5 w-5" />
                </div>
                <h3 className="mt-4 text-base font-semibold">{f.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-500 dark:text-slate-400">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Decay Prediction & Personalized Learning */}
      <section id="decay-prediction" className="border-t border-slate-200/70 bg-white py-20 dark:border-slate-800 dark:bg-slate-900/50">
        <div className="mx-auto grid max-w-6xl gap-10 px-4 sm:px-6 lg:grid-cols-2">
          <div className="memora-card p-7">
            <span className="rounded-full bg-[#6558E8]/10 px-3 py-1 text-xs font-semibold text-[#6558E8]">
              Knowledge Decay Prediction
            </span>
            <h3 className="mt-4 text-2xl font-bold tracking-tight">Scientific &amp; transparent predictions</h3>
            <p className="mt-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
              MEMORA AI never invents fake percentages. When you start a new topic, the dashboard clearly indicates
              when it is collecting baseline data. As you complete assessments and revisions, Scikit-learn models
              quantify your personal forgetting rate alongside confidence intervals.
            </p>
            <ul className="mt-5 space-y-2.5 text-sm text-slate-600 dark:text-slate-300">
              <li className="flex items-center gap-2.5">
                <CheckCircle2 className="h-4 w-4 text-[#16A37A]" />
                Separate estimates for current retention and future assessment score
              </li>
              <li className="flex items-center gap-2.5">
                <CheckCircle2 className="h-4 w-4 text-[#16A37A]" />
                Tracks elapsed time, revision spacing, response time, and difficulty
              </li>
              <li className="flex items-center gap-2.5">
                <CheckCircle2 className="h-4 w-4 text-[#16A37A]" />
                Explicit uncertainty bounds (±%) reported on every forecast
              </li>
            </ul>
          </div>

          <div id="why-memora" className="memora-card p-7">
            <span className="rounded-full bg-[#16A37A]/10 px-3 py-1 text-xs font-semibold text-[#16A37A]">
              Personalized Learning — Why MEMORA AI?
            </span>
            <h3 className="mt-4 text-2xl font-bold tracking-tight">Built around what you actually remember</h3>
            <p className="mt-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
              Traditional LMS platforms stop once you watch a lecture or submit an assignment. MEMORA AI continuously
              models memory decay across every subject so exam preparation becomes calm, targeted, and data-driven.
            </p>
            <div className="mt-6 grid grid-cols-2 gap-3.5 text-sm">
              <div className="rounded-xl border border-slate-200/80 p-3.5 dark:border-slate-800">
                <ShieldCheck className="h-4 w-4 text-[#6558E8]" />
                <p className="mt-2 font-semibold">Private Student Vault</p>
                <p className="mt-1 text-xs text-slate-500">Isolated per-account history and documents</p>
              </div>
              <div className="rounded-xl border border-slate-200/80 p-3.5 dark:border-slate-800">
                <Target className="h-4 w-4 text-[#16A37A]" />
                <p className="mt-2 font-semibold">Zero Hallucinated Scope</p>
                <p className="mt-1 text-xs text-slate-500">Only confirmed topics enter your tracker</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200/80 bg-[#F8FAFC] py-10 dark:border-slate-800 dark:bg-[#0B0F19]">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 text-xs text-slate-500 sm:flex-row sm:px-6">
          <div className="flex items-center gap-2 font-semibold text-slate-700 dark:text-slate-200">
            <BrainCircuit className="h-4 w-4 text-[#6558E8]" />
            MEMORA AI — Learn Today. Remember Tomorrow.
          </div>
          <p>Intelligent Knowledge Decay Prediction &amp; Adaptive Learning Platform</p>
        </div>
      </footer>
    </div>
  );
};
