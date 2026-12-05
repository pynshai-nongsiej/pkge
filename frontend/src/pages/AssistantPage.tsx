import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  BookOpen,
  Bot,
  FileText,
  History,
  MessageSquarePlus,
  Send,
  Sparkles,
  StickyNote,
  Trash2,
  User as UserIcon,
  X,
} from "lucide-react";
import clsx from "clsx";
import { api, ApiError } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { PageHeader } from "@/components/ui/PageHeader";
import { Markdown } from "@/components/ui/Markdown";
import { LoadingBlock } from "@/components/ui/Spinner";
import { toast } from "@/store/ui";
import { timeAgo } from "@/lib/format";
import type { ChatMessage, Citation, Conversation, Evidence, GraphFact } from "@/types";

const SUGGESTIONS = [
  "What do I know about Python?",
  "Summarize my notes on machine learning.",
  "Which people are connected to my projects?",
  "What relationships exist around knowledge graphs?",
];

function citationLink(citation: Citation): string {
  if (citation.kind === "document") return `/documents/${citation.id}`;
  if (citation.kind === "note") return `/notes/${citation.id}`;
  return `/entities/${citation.id}`;
}

function CitationIcon({ kind }: { kind: string }) {
  if (kind === "document") return <FileText size={12} />;
  if (kind === "note") return <StickyNote size={12} />;
  return <BookOpen size={12} />;
}

export function AssistantPage() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [loadingThread, setLoadingThread] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  const { data: initialConversations } = useAsync(() => api.conversations(), []);

  useEffect(() => {
    if (initialConversations) setConversations(initialConversations);
  }, [initialConversations]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, sending]);

  const refreshConversations = async () => {
    try {
      setConversations(await api.conversations());
    } catch {
      /* non-critical */
    }
  };

  const openConversation = async (id: string) => {
    setActiveId(id);
    setHistoryOpen(false);
    setLoadingThread(true);
    try {
      const detail = await api.conversation(id);
      setMessages(detail.messages);
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Could not open conversation");
    } finally {
      setLoadingThread(false);
    }
  };

  const newChat = () => {
    setActiveId(null);
    setMessages([]);
    setInput("");
    setHistoryOpen(false);
  };

  const deleteConversation = async (id: string) => {
    try {
      await api.deleteConversation(id);
      setConversations((current) => current.filter((item) => item.id !== id));
      if (activeId === id) newChat();
      toast.success("Conversation deleted.");
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Delete failed");
    }
  };

  const send = async (text?: string) => {
    const message = (text ?? input).trim();
    if (!message || sending) return;
    setInput("");
    const optimistic: ChatMessage = {
      id: `temp-${Date.now()}`,
      role: "user",
      content: message,
      mode: "user",
      citations: [],
      evidence: [],
      created_at: new Date().toISOString(),
    };
    setMessages((current) => [...current, optimistic]);
    setSending(true);
    try {
      const response = await api.chat({ message, conversation_id: activeId || undefined });
      setActiveId(response.conversation_id);
      setMessages((current) => [
        ...current,
        {
          id: response.message_id,
          role: "assistant",
          content: response.answer,
          mode: response.mode,
          citations: response.citations,
          evidence: response.evidence,
          graph_facts: response.graph_facts,
          created_at: response.created_at,
        },
      ]);
      void refreshConversations();
    } catch (error) {
      setMessages((current) => current.filter((item) => item.id !== optimistic.id));
      toast.error(error instanceof ApiError ? error.message : "The assistant could not respond");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow="Grounded AI"
        title="Assistant"
        description="Ask questions about your knowledge. Answers cite retrieved sources — and say so when evidence is missing."
        actions={
          <>
            <button className="btn-ghost lg:hidden" onClick={() => setHistoryOpen((value) => !value)}>
              <History size={15} /> History
            </button>
            <button className="btn-primary" onClick={newChat}>
              <MessageSquarePlus size={16} /> New chat
            </button>
          </>
        }
      />

      <div className="grid gap-4 lg:grid-cols-[260px_1fr]">
        <aside className={clsx("panel h-fit p-2 lg:block", historyOpen ? "block" : "hidden")}>
          <div className="flex items-center justify-between px-2 py-2">
            <p className="section-title">Conversations</p>
            <button className="text-ink-500 hover:text-white lg:hidden" onClick={() => setHistoryOpen(false)} aria-label="Close history">
              <X size={15} />
            </button>
          </div>
          <div className="max-h-[60vh] space-y-1 overflow-y-auto">
            {conversations.length === 0 && (
              <p className="px-2 py-4 text-xs text-ink-500">No conversations yet.</p>
            )}
            {conversations.map((conversation) => (
              <div
                key={conversation.id}
                className={clsx(
                  "group flex items-center gap-2 rounded-lg px-2.5 py-2 transition",
                  activeId === conversation.id ? "bg-accent/15" : "hover:bg-white/[0.05]",
                )}
              >
                <button className="min-w-0 flex-1 text-left" onClick={() => openConversation(conversation.id)}>
                  <p className="truncate text-xs font-medium text-ink-100">{conversation.title}</p>
                  <p className="text-[10px] text-ink-500">{conversation.message_count} messages · {timeAgo(conversation.updated_at)}</p>
                </button>
                <button
                  className="shrink-0 text-ink-600 opacity-0 transition hover:text-rose group-hover:opacity-100"
                  onClick={() => deleteConversation(conversation.id)}
                  aria-label="Delete conversation"
                >
                  <Trash2 size={13} />
                </button>
              </div>
            ))}
          </div>
        </aside>

        <div className="panel flex h-[calc(100vh-210px)] min-h-[540px] flex-col">
          <div className="flex-1 overflow-y-auto p-4 sm:p-5">
            {loadingThread ? (
              <LoadingBlock label="Opening conversation…" />
            ) : messages.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center gap-4 text-center">
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-accent/30 to-mint/20 text-accent-soft">
                  <Sparkles size={26} />
                </div>
                <div>
                  <h3 className="text-base font-semibold text-white">Ask your knowledge graph</h3>
                  <p className="mx-auto mt-1 max-w-sm text-sm text-ink-400">
                    I only answer from your ingested sources. If there is no evidence, I will tell you.
                  </p>
                </div>
                <div className="flex max-w-md flex-wrap justify-center gap-2">
                  {SUGGESTIONS.map((suggestion) => (
                    <button key={suggestion} className="chip hover:text-white" onClick={() => send(suggestion)}>
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-5">
                {messages.map((message) => (
                  <MessageBubble key={message.id} message={message} />
                ))}
                {sending && (
                  <div className="flex items-start gap-3">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/15 text-accent-soft">
                      <Bot size={16} />
                    </div>
                    <div className="flex items-center gap-1.5 rounded-2xl border border-white/[0.07] bg-white/[0.03] px-4 py-3">
                      <span className="h-1.5 w-1.5 animate-pulse-soft rounded-full bg-ink-300" />
                      <span className="h-1.5 w-1.5 animate-pulse-soft rounded-full bg-ink-300 [animation-delay:150ms]" />
                      <span className="h-1.5 w-1.5 animate-pulse-soft rounded-full bg-ink-300 [animation-delay:300ms]" />
                    </div>
                  </div>
                )}
                <div ref={endRef} />
              </div>
            )}
          </div>

          <div className="border-t border-white/[0.06] p-3">
            <form
              onSubmit={(event) => {
                event.preventDefault();
                void send();
              }}
              className="flex items-end gap-2"
            >
              <textarea
                value={input}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    void send();
                  }
                }}
                rows={1}
                placeholder="Ask about your notes, documents, and connections…"
                className="input max-h-32 min-h-[44px] flex-1 resize-none py-3"
              />
              <button type="submit" className="btn-primary h-[44px] px-4" disabled={sending || !input.trim()}>
                <Send size={16} />
              </button>
            </form>
            <p className="mt-1.5 px-1 text-[10px] text-ink-600">
              Answers are grounded in retrieved evidence. Verify important details in the cited sources.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";
  const [showEvidence, setShowEvidence] = useState(false);
  const [showFacts, setShowFacts] = useState(false);
  return (
    <div className={clsx("flex items-start gap-3", isUser && "flex-row-reverse")}>
      <div
        className={clsx(
          "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg",
          isUser ? "bg-sky/15 text-sky" : "bg-accent/15 text-accent-soft",
        )}
      >
        {isUser ? <UserIcon size={16} /> : <Bot size={16} />}
      </div>
      <div className={clsx("min-w-0 max-w-[85%]", isUser && "text-right")}>
        <div
          className={clsx(
            "inline-block rounded-2xl border px-4 py-2.5 text-left",
            isUser
              ? "border-sky/20 bg-sky/10 text-ink-100"
              : "border-white/[0.07] bg-white/[0.03]",
          )}
        >
          {isUser ? (
            <p className="whitespace-pre-wrap text-sm">{message.content}</p>
          ) : (
            <>
              <div className="mb-1.5 flex items-center gap-2">
                <span className={clsx("chip", message.mode === "extractive" ? "text-ink-300" : "text-accent-soft")}>
                  {message.mode === "extractive" ? "Extractive synthesis" : message.mode}
                </span>
              </div>
              <Markdown content={message.content} className="text-sm" />
            </>
          )}
        </div>

        {!isUser && message.citations.length > 0 && (
          <div className="mt-2 space-y-1.5">
            {message.citations.map((citation) => (
              <Link
                key={`${citation.index}-${citation.id}`}
                to={citationLink(citation)}
                className="flex items-start gap-2 rounded-lg border border-white/[0.06] bg-white/[0.02] px-2.5 py-1.5 text-left transition hover:border-white/[0.14]"
              >
                <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded bg-accent/20 text-[9px] font-bold text-accent-soft">
                  {citation.index}
                </span>
                <CitationIcon kind={citation.kind} />
                <div className="min-w-0">
                  <p className="truncate text-[11px] font-semibold text-ink-100">{citation.title}</p>
                  {citation.snippet && <p className="line-clamp-1 text-[10px] text-ink-500">{citation.snippet}</p>}
                </div>
              </Link>
            ))}
          </div>
        )}

        {!isUser && message.evidence.length > 0 && (
          <div className="mt-1.5">
            <button className="text-[10px] text-ink-500 hover:text-ink-300" onClick={() => setShowEvidence((value) => !value)}>
              {showEvidence ? "Hide" : "Show"} {message.evidence.length} evidence passage{message.evidence.length === 1 ? "" : "s"}
            </button>
            {showEvidence && (
              <div className="mt-1.5 space-y-1.5">
                {message.evidence.map((evidence: Evidence) => (
                  <div key={evidence.source_id} className="rounded-lg border border-white/[0.06] bg-ink-900/50 p-2.5 text-left">
                    <p className="text-[10px] font-semibold uppercase tracking-wide text-ink-500">
                      {evidence.title} · score {evidence.score.toFixed(3)}
                    </p>
                    <p className="mt-1 line-clamp-3 text-[11px] text-ink-400">{evidence.text}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {!isUser && (message.graph_facts?.length || 0) > 0 && (
          <div className="mt-1.5">
            <button className="text-[10px] text-ink-500 hover:text-ink-300" onClick={() => setShowFacts((value) => !value)}>
              {showFacts ? "Hide" : "Show"} {message.graph_facts!.length} graph fact{message.graph_facts!.length === 1 ? "" : "s"}
            </button>
            {showFacts && (
              <div className="mt-1.5 space-y-1.5">
                {message.graph_facts!.map((fact: GraphFact, index) => (
                  <div
                    key={`${fact.source}-${fact.relationship}-${fact.target}-${index}`}
                    className="rounded-lg border border-white/[0.06] bg-ink-900/50 p-2.5 text-left"
                  >
                    <p className="text-[11px] text-ink-300">
                      <span className="font-semibold text-white">{fact.source}</span>
                      <span className="mx-1 text-[10px] uppercase tracking-wide text-accent-soft">
                        {fact.relationship.replace(/_/g, " ")}
                      </span>
                      <span className="font-semibold text-white">{fact.target}</span>
                    </p>
                    <p className="mt-0.5 text-[10px] text-ink-500">
                      Confidence {Math.round(fact.confidence * 100)}%
                    </p>
                    {fact.evidence && (
                      <p className="mt-1 line-clamp-2 text-[10px] italic text-ink-400">“{fact.evidence}”</p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
