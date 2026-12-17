import React, { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowRight, BrainCircuit, KeyRound, Lock, Mail, Sparkles, User } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { User as UserType } from "../types";

type AuthMode = "login" | "register" | "forgot";

export const AuthPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialMode = (searchParams.get("mode") as AuthMode) || "login";
  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [generatedTokenHint, setGeneratedTokenHint] = useState<string | null>(null);
  const [newPassword, setNewPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const { loginWithToken } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    setLoading(true);
    try {
      if (mode === "register") {
        const res = await apiRequest<{ access_token: string; user: UserType }>("/api/auth/register", {
          method: "POST",
          body: JSON.stringify({ email, password, full_name: fullName }),
        });
        loginWithToken(res.access_token, res.user);
        navigate(res.user.onboarding_completed ? "/dashboard" : "/onboarding");
      } else if (mode === "login") {
        const res = await apiRequest<{ access_token: string; user: UserType }>("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({ email, password }),
        });
        loginWithToken(res.access_token, res.user);
        navigate(res.user.onboarding_completed ? "/dashboard" : "/onboarding");
      } else if (mode === "forgot") {
        if (!generatedTokenHint && !resetToken) {
          const res = await apiRequest<{ message: string; reset_token?: string | null }>(
            "/api/auth/forgot-password",
            {
              method: "POST",
              body: JSON.stringify({ email }),
            }
          );
          setInfo(res.message);
          if (res.reset_token) {
            setGeneratedTokenHint(res.reset_token);
            setResetToken(res.reset_token);
          }
        } else {
          const res = await apiRequest<{ message: string }>("/api/auth/reset-password", {
            method: "POST",
            body: JSON.stringify({ token: resetToken, new_password: newPassword }),
          });
          setInfo(res.message);
          setGeneratedTokenHint(null);
          setResetToken("");
          setNewPassword("");
          setMode("login");
        }
      }
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  const handleDemoLogin = async () => {
    setError(null);
    setLoading(true);
    try {
      const res = await apiRequest<{ access_token: string; user: UserType }>("/api/auth/demo-login", {
        method: "POST",
      });
      loginWithToken(res.access_token, res.user);
      navigate("/dashboard");
    } catch (err: any) {
      setError(err.message || "Could not start demo mode");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#F8FAFC] px-4 py-12 dark:bg-[#0B0F19]">
      <Link to="/" className="mb-8 flex items-center gap-2.5">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#6558E8] text-white">
          <BrainCircuit className="h-5 w-5" />
        </div>
        <span className="text-lg font-semibold tracking-tight">
          MEMORA <span className="text-[#6558E8]">AI</span>
        </span>
      </Link>

      <div className="memora-card w-full max-w-md p-7 shadow-elevated">
        <div className="mb-6">
          <h1 className="text-xl font-semibold text-slate-900 dark:text-white">
            {mode === "login"
              ? "Welcome back"
              : mode === "register"
              ? "Create your student account"
              : "Reset your password"}
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            {mode === "login"
              ? "Sign in to access your private knowledge retention history."
              : mode === "register"
              ? "Start tracking what you remember and predicting knowledge decay."
              : "Request a secure reset token for your account."}
          </p>
        </div>

        {/* Tabs */}
        <div className="mb-5 grid grid-cols-2 rounded-xl bg-slate-100 p-1 text-xs font-medium dark:bg-slate-800">
          <button
            type="button"
            onClick={() => {
              setMode("login");
              setError(null);
            }}
            className={`rounded-lg py-2 transition ${
              mode === "login"
                ? "bg-white text-slate-900 shadow-xs dark:bg-slate-700 dark:text-white"
                : "text-slate-500 hover:text-slate-800 dark:text-slate-400"
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("register");
              setError(null);
            }}
            className={`rounded-lg py-2 transition ${
              mode === "register"
                ? "bg-white text-slate-900 shadow-xs dark:bg-slate-700 dark:text-white"
                : "text-slate-500 hover:text-slate-800 dark:text-slate-400"
            }`}
          >
            Register
          </button>
        </div>

        {error ? (
          <div className="mb-4 rounded-xl border border-[#E35D6A]/30 bg-[#E35D6A]/10 px-3.5 py-2.5 text-xs font-medium text-[#E35D6A]">
            {error}
          </div>
        ) : null}

        {info ? (
          <div className="mb-4 rounded-xl border border-[#16A37A]/30 bg-[#16A37A]/10 px-3.5 py-2.5 text-xs font-medium text-[#16A37A]">
            {info}
          </div>
        ) : null}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === "register" ? (
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Full Name
              </label>
              <div className="relative">
                <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g., Priya Nair"
                  className="memora-input pl-9"
                />
              </div>
            </div>
          ) : null}

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300">
              Email Address
            </label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="student@university.edu"
                className="memora-input pl-9"
              />
            </div>
          </div>

          {mode !== "forgot" ? (
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="password"
                  required
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 6 characters"
                  className="memora-input pl-9"
                />
              </div>
            </div>
          ) : null}

          {mode === "forgot" && (generatedTokenHint || resetToken) ? (
            <>
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300">
                  Reset Token
                </label>
                <div className="relative">
                  <KeyRound className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    type="text"
                    required
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    className="memora-input pl-9"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300">
                  New Password
                </label>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Minimum 6 characters"
                  className="memora-input"
                />
              </div>
            </>
          ) : null}

          <button type="submit" disabled={loading} className="memora-btn-primary w-full py-2.5">
            {loading
              ? "Please wait..."
              : mode === "login"
              ? "Sign In"
              : mode === "register"
              ? "Create Account"
              : generatedTokenHint
              ? "Confirm New Password"
              : "Generate Reset Token"}
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        <div className="mt-4 flex items-center justify-between text-xs">
          {mode !== "forgot" ? (
            <button
              type="button"
              onClick={() => {
                setMode("forgot");
                setError(null);
                setInfo(null);
              }}
              className="text-[#6558E8] hover:underline"
            >
              Forgot password?
            </button>
          ) : (
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setGeneratedTokenHint(null);
                setResetToken("");
              }}
              className="text-[#6558E8] hover:underline"
            >
              Back to Sign In
            </button>
          )}
        </div>

        <div className="mt-6 border-t border-slate-100 pt-5 dark:border-slate-800">
          <button
            type="button"
            disabled={loading}
            onClick={handleDemoLogin}
            className="memora-btn-secondary w-full text-xs"
          >
            <Sparkles className="h-3.5 w-3.5 text-[#6558E8]" />
            Explore Demo Mode (Sample Student Account)
          </button>
          <p className="mt-2 text-center text-[11px] text-slate-400">
            Demo Mode uses an isolated sample dataset. Real student accounts start clean.
          </p>
        </div>
      </div>
    </div>
  );
};
