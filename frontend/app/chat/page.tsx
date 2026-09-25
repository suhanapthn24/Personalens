"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import type { ChatMessage } from "@/types";
import { MessageCircle, Send, Sparkles } from "lucide-react";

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
      setMessages((m) => [
        ...m,
        { role: "assistant", content: res.response, sources: res.grounded_on?.sources },
      ]);
    } catch (e) {
      setMessages((m) => [...m, { role: "assistant", content: `Error: ${(e as Error).message}` }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="max-w-2xl flex flex-col h-[70vh]">
      <div className="mb-4 flex items-center gap-3">
        <div className="flex items-center justify-center w-11 h-11 rounded-xl bg-primary/10 text-primary shrink-0">
          <MessageCircle size={22} />
        </div>
        <div>
          <h1 className="text-2xl font-semibold text-foreground">Ask PersonaLens</h1>
          <p className="text-muted-foreground text-sm">
            Responses are grounded in your actual learner state and course material, not generic advice.
          </p>
        </div>
      </div>
      <div className="flex-1 overflow-y-auto card mb-4 space-y-3">
        {messages.length === 0 && (
          <div className="h-full flex flex-col items-center justify-center text-center text-muted-foreground gap-2">
            <Sparkles size={22} className="text-muted-foreground/60" />
            <p className="text-sm">
              Try: &quot;What should I study today?&quot; or &quot;Why am I weak in Bayes Theorem?&quot;
            </p>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={m.role === "user" ? "text-right" : "text-left"}>
            <span
              className={`inline-block px-3 py-2 rounded-lg text-sm max-w-[85%] whitespace-pre-wrap ${
                m.role === "user"
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted text-foreground"
              }`}
            >
              {m.content}
            </span>
            {m.sources && m.sources.length > 0 && (
              <div className="mt-1 max-w-[85%] inline-block text-left">
                <details className="text-xs text-muted-foreground">
                  <summary className="cursor-pointer hover:text-foreground">
                    {m.sources.length} source{m.sources.length === 1 ? "" : "s"}
                  </summary>
                  <ul className="mt-1 space-y-1 pl-3 border-l border-border">
                    {m.sources.map((s, si) => (
                      <li key={si}>
                        <span className="font-medium text-foreground">
                          {s.filename}
                          {s.page_or_slide != null ? `, p.${s.page_or_slide}` : ""}
                        </span>
                        <span className="text-muted-foreground"> — {s.snippet}…</span>
                      </li>
                    ))}
                  </ul>
                </details>
              </div>
            )}
          </div>
        ))}
        {loading && (
          <div className="flex items-center gap-1 text-muted-foreground text-sm">
            <span className="w-1.5 h-1.5 rounded-full bg-current animate-bounce [animation-delay:-0.3s]" />
            <span className="w-1.5 h-1.5 rounded-full bg-current animate-bounce [animation-delay:-0.15s]" />
            <span className="w-1.5 h-1.5 rounded-full bg-current animate-bounce" />
          </div>
        )}
      </div>
      <div className="flex gap-2">
        <input
          className="field flex-1"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
          placeholder="Ask a question…"
        />
        <button onClick={send} disabled={loading || !input.trim()} className="btn-primary">
          <Send size={16} />
          Send
        </button>
      </div>
    </div>
  );
}
