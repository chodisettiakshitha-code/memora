import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { BookOpen, Loader2, Send, Sparkles, Trash2 } from "lucide-react";
import { apiRequest } from "../api/client";
import { AppLayout } from "../components/Layout";
import { PageHeader } from "../components/UI";
import { TopicItem } from "../types";

interface Message {
  id?: number;
  role: "user" | "assistant";
  content: string;
  citations?: { source: string; excerpt: string; score: number }[];
  is_external_explanation?: boolean;
  created_at?: string;
}

export const AssistantPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [topics, setTopics] = useState<TopicItem[]>([]);
  const [selectedTopicId, setSelectedTopicId] = useState<string>(searchParams.get("topicId") || "");
  const [messages, setMessages] = useState<Message[]>([]);
  const [provider, setProvider] = useState("local_document_grounded");
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);

  const loadHistory = async () => {
    const [tData, hData] = await Promise.all([
      apiRequest<TopicItem[]>("/api/topics"),
      apiRequest<{ provider: string; messages: Message[] }>("/api/assistant/history"),
    ]);
    setTopics(tData);
    setMessages(hData.messages || []);
    setProvider(hData.provider);
  };

  useEffect(() => {
    loadHistory().catch(() => {});
  }, []);

  const sendQuery = async (messageText: string, action = "chat") => {
    if (!messageText.trim()) return;
    setSending(true);
    const userMsg: Message = { role: "user", content: messageText };
    setMessages((prev) => [...prev, userMsg]);
    if (action === "chat") setInput("");

    try {
      const res = await apiRequest<Message>("/api/assistant/query", {
        method: "POST",
        body: JSON.stringify({
          message: messageText,
          topic_id: selectedTopicId ? Number(selectedTopicId) : null,
          action,
        }),
      });
      setMessages((prev) => [...prev, res]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Error: ${err.message || "Could not reach assistant"}` },
      ]);
    } finally {
      setSending(false);
    }
  };

  const clearHistory = async () => {
    await apiRequest("/api/assistant/history", { method: "DELETE" });
    setMessages([]);
  };

  const quickActions = [
    { label: "Summarize Topic", action: "summarize", prompt: "Summarize this topic from my study material." },
    { label: "Generate Flashcards", action: "flashcards", prompt: "Create flashcards for this topic." },
    { label: "Practice Questions", action: "practice_questions", prompt: "Generate practice questions from my notes." },
    { label: "Recommend Weak Topics", action: "weak_topics", prompt: "Which of my topics are weakest right now?" },
    { label: "Why Revise This?", action: "revision_reason", prompt: "Explain why this topic needs revision." },
  ];

  return (
    <AppLayout>
      <PageHeader
        title="AI Learning Assistant"
        subtitle={`Document-grounded tutor (${provider === "local_document_grounded" ? "Local Grounded Retrieval" : provider})`}
        actions={
          <button onClick={clearHistory} className="memora-btn-secondary text-xs">
            <Trash2 className="h-3.5 w-3.5" /> Clear Chat
          </button>
        }
      />

      <div className="memora-card flex h-[calc(100vh-220px)] min-h-[500px] flex-col overflow-hidden">
        {/* Topic Context & Quick Actions */}
        <div className="border-b border-slate-100 p-4 dark:border-slate-800">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-[#6558E8]" />
              <select
                value={selectedTopicId}
                onChange={(e) => setSelectedTopicId(e.target.value)}
                className="memora-input py-1.5 text-xs sm:w-72"
              >
                <option value="">All Uploaded Materials &amp; Topics</option>
                {topics.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} ({t.subject_name})
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {quickActions.map((qa) => (
                <button
                  key={qa.action}
                  type="button"
                  disabled={sending}
                  onClick={() => sendQuery(qa.prompt, qa.action)}
                  className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 transition hover:border-[#6558E8] hover:text-[#6558E8] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  {qa.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {messages.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#6558E8]/10 text-[#6558E8]">
                <Sparkles className="h-6 w-6" />
              </div>
              <p className="text-sm font-semibold">Ask anything about your study materials</p>
              <p className="mt-1 max-w-md text-xs text-slate-500">
                MEMORA AI grounds answers strictly in your uploaded PDFs, slides, and notes, and clearly flags when
                an answer falls outside your uploaded syllabus.
              </p>
            </div>
          ) : (
            messages.map((m, idx) => (
              <div key={idx} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                <div
                  className={`max-w-3xl rounded-2xl px-4 py-3 text-xs leading-relaxed ${
                    m.role === "user"
                      ? "bg-[#6558E8] text-white"
                      : "border border-slate-200/80 bg-slate-50/70 text-slate-800 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-100"
                  }`}
                >
                  <div className="whitespace-pre-wrap">{m.content}</div>
                  {m.citations && m.citations.length > 0 ? (
                    <div className="mt-2.5 border-t border-slate-200/70 pt-2 text-[11px] text-slate-500 dark:border-slate-700 dark:text-slate-400">
                      <span className="font-semibold">Sources cited:</span>{" "}
                      {m.citations.map((c) => c.source).join(" · ")}
                    </div>
                  ) : null}
                </div>
              </div>
            ))
          )}
          {sending ? (
            <div className="flex items-center gap-2 text-xs text-slate-400">
              <Loader2 className="h-3.5 w-3.5 animate-spin" /> Searching your study materials...
            </div>
          ) : null}
        </div>

        {/* Input */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuery(input, "chat");
          }}
          className="flex gap-2 border-t border-slate-100 p-4 dark:border-slate-800"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask to explain a concept, compare topics, or review a weak area..."
            className="memora-input flex-1"
          />
          <button type="submit" disabled={sending || !input.trim()} className="memora-btn-primary">
            <Send className="h-4 w-4" /> Send
          </button>
        </form>
      </div>
    </AppLayout>
  );
};
