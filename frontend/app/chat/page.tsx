"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import type { ChatMessage } from "@/types";

const USER_ID = "demo_user";

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  async function send() {
    if (!input.trim()) return;
    const userMsg: ChatMessage = { role: "user", content: input };
    setMessages((m) => [...m, userMsg]);
    setInput("");
    setLoading(true);
    try {
      const res = await api.sendChat(USER_ID, userMsg.content);
      setMessages((m) => [...m, { role: "assistant", content: res.response }]);
    } catch (e) {
      setMessages((m) => [...m, { role: "assistant", content: `Error: ${(e as Error).message}` }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="max-w-2xl flex flex-col h-[70vh]">
      <h1 className="text-2xl font-semibold mb-2">Ask PersonaLens</h1>
      <p className="text-slate-600 mb-4 text-sm">
        Responses are grounded in your actual learner state and course material, not generic advice.
      </p>
      <div className="flex-1 overflow-y-auto card mb-4 space-y-3">
        {messages.length === 0 && (
          <p className="text-slate-400 text-sm">
            Try: &quot;What should I study today?&quot; or &quot;Why am I weak in Bayes Theorem?&quot;
          </p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={m.role === "user" ? "text-right" : "text-left"}>
            <span
              className={`inline-block px-3 py-2 rounded-lg text-sm max-w-[85%] ${
                m.role === "user" ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-800"
              }`}
            >
              {m.content}
            </span>
          </div>
        ))}
        {loading && <p className="text-slate-400 text-sm">Thinking…</p>}
      </div>
      <div className="flex gap-2">
        <input
          className="flex-1 border border-slate-300 rounded-md px-3 py-2"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
          placeholder="Ask a question…"
        />
        <button onClick={send} className="bg-blue-600 text-white px-4 py-2 rounded-md font-medium">
          Send
        </button>
      </div>
    </div>
  );
}
