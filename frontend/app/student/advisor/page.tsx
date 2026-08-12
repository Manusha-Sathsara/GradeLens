"use client";

import { useState } from "react";
import { BookOpen, Send } from "lucide-react";
import { AppShell } from "@/components/ui/AppShell";
import { Badge } from "@/components/ui/Badge";
import { api } from "@/lib/api";
import { isDevAuthEnabled } from "@/lib/dev-session";
import type { AdvisorCitation } from "@/lib/types";

interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: AdvisorCitation[];
}

const SUGGESTED_QUESTIONS = [
  "How does the repeat attempt C-cap affect my Weighted FGPA?",
  "What are the exact requirements for First Class Honours?",
  "Which modules are excluded from GPA calculations as Non-GPA?",
  "How are MEDICAL and HOLD result statuses treated in my SGPA?",
];

function getLocalHandbookFallback(question: string): {
  answer: string;
  citations: AdvisorCitation[];
} {
  const q = question.toLowerCase();
  if (q.includes("repeat") || q.includes("cap")) {
    return {
      answer:
        "Under Faculty of Computing regulations, when a student repeats a module (attempt_number >= 2), the maximum grade point awarded toward SGPA, CGPA, and Weighted FGPA is capped at C (2.00), regardless of whether a higher grade is earned on the repeat sitting. A maximum of 2 repeat attempts (3 total attempts) is permitted per module.",
      citations: [
        {
          section: "Examination Criteria — Repeat Attempts",
          page: "pp. 89–92",
          excerpt:
            "Candidates repeating an examination unit shall have their maximum grade point capped at C (2.00) for GPA computation.",
        },
      ],
    };
  }
  if (q.includes("first class") || q.includes("honours") || q.includes("class")) {
    return {
      answer:
        "First Class Honours requires a Weighted Final GPA (FGPA = 0.2·Y1 + 0.2·Y2 + 0.3·Y3 + 0.3·Y4, rounded to 2 decimal places) of 3.70 or above, with all contributing GPA modules completed at grade C or higher within the minimum four-year academic period.",
      citations: [
        {
          section: "Award of Classes — BScHons Regulations",
          page: "pp. 93–94",
          excerpt:
            "First Class: FGPA 3.70–4.00; Second Class (Upper): 3.30–3.69; Second Class (Lower): 2.70–3.29; Pass: 2.00–2.69.",
        },
      ],
    };
  }
  return {
    answer:
      "Non-GPA modules (such as IS1110 Communication Skills I, IS1111 Academic Integrity, IS2112 Professional Ethics & Law, and IS-EGP/EAP/EBP English units) must be passed to satisfy graduation criteria, but their credits and grade points are excluded from the GPA numerator and denominator. Pending HOLD or MEDICAL grades are likewise excluded until resolved, whereas AB is recorded as 0.00.",
    citations: [
      {
        section: "Curriculum Credit & GPA Exclusion Policy",
        page: "pp. 17–20, 89",
        excerpt:
          "Non-GPA courses contribute toward credit completion verification only and do not enter the weighted GPA formula.",
      },
    ],
  };
}

export default function StudentAdvisorPage() {
  const [messages, setMessages] = useState<ChatTurn[]>([
    {
      id: "intro",
      role: "assistant",
      content:
        "Ask any question regarding Sabaragamuwa Faculty of Computing examination regulations, credit requirements, repeat rules, or class boundaries. Answers cite the 2022/2023 Student Handbook.",
      citations: [
        {
          section: "FOC-SHB-2022-2023 Knowledge Base",
          page: "Official Policy",
          excerpt: "Grounded in Senate-approved Faculty of Computing Student Handbook 2022/2023.",
        },
      ],
    },
  ]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);

  const sendQuestion = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;

    const userMsg: ChatTurn = {
      id: `u-${Date.now()}`,
      role: "user",
      content: trimmed,
    };

    const history = messages.map((m) => ({
      role: m.role,
      content: m.content,
    }));

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setSending(true);

    try {
      const res = await api.askAdvisor(trimmed, history);
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: res.answer,
          citations: res.citations,
        },
      ]);
    } catch {
      if (isDevAuthEnabled()) {
        const fallback = getLocalHandbookFallback(trimmed);
        setMessages((prev) => [
          ...prev,
          {
            id: `a-${Date.now()}`,
            role: "assistant",
            content: fallback.answer,
            citations: fallback.citations,
          },
        ]);
      } else {
        setMessages((prev) => [
          ...prev,
          {
            id: `a-${Date.now()}`,
            role: "assistant",
            content:
              "Unable to reach the Handbook RAG service at this moment. Please verify backend connectivity and try again.",
          },
        ]);
      }
    } finally {
      setSending(false);
    }
  };

  return (
    <AppShell
      portal="student"
      title="Handbook Advisor"
      subtitle="Policy answers grounded in FOC-SHB-2022-2023 with verified citations"
    >
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-4">
          <div className="rounded-[12px] border border-hairline bg-card p-5">
            <div className="flex items-center gap-2 text-sm font-medium text-ink-primary">
              <BookOpen className="h-4 w-4 text-accent" strokeWidth={1.5} />
              <span>Suggested policy queries</span>
            </div>
            <p className="mt-1 text-xs text-ink-muted">
              Select a regulation topic to inspect the handbook ruling.
            </p>
            <div className="mt-4 space-y-2">
              {SUGGESTED_QUESTIONS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => sendQuestion(q)}
                  className="w-full rounded-[8px] border border-hairline bg-base px-3 py-2.5 text-left text-xs leading-relaxed text-ink-secondary hover:border-hairline-strong hover:bg-raised hover:text-ink-primary transition-colors"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="flex h-[640px] flex-col rounded-[12px] border border-hairline bg-card lg:col-span-8">
          <div className="flex-1 space-y-4 overflow-y-auto p-5 sm:p-6">
            {messages.map((m) => (
              <div
                key={m.id}
                className={
                  m.role === "user"
                    ? "ml-auto max-w-[85%] rounded-[12px] border border-accent/25 bg-accent-subtle px-4 py-3 text-sm text-ink-primary"
                    : "mr-auto max-w-[92%] space-y-3 rounded-[12px] border border-hairline bg-base px-4 py-3.5 text-sm text-ink-primary"
                }
              >
                <div className="text-xs font-medium text-ink-muted">
                  {m.role === "user" ? "Your query" : "FOC Handbook Advisor"}
                </div>
                <p className="leading-relaxed whitespace-pre-line">{m.content}</p>

                {m.citations && m.citations.length > 0 ? (
                  <div className="space-y-2 border-t border-hairline pt-3">
                    {m.citations.map((c, idx) => (
                      <details
                        key={idx}
                        className="rounded-[8px] border border-hairline bg-card px-3 py-2 text-xs"
                      >
                        <summary className="flex cursor-pointer items-center justify-between gap-2 font-medium text-ink-secondary">
                          <span>{c.section}</span>
                          {c.page ? (
                            <Badge tone="neutral" mono>
                              {c.page}
                            </Badge>
                          ) : null}
                        </summary>
                        <p className="mt-2 text-ink-muted leading-relaxed">
                          {c.excerpt}
                        </p>
                      </details>
                    ))}
                  </div>
                ) : null}
              </div>
            ))}
            {sending ? (
              <div className="text-xs text-ink-muted">
                Retrieving handbook clauses...
              </div>
            ) : null}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendQuestion(input);
            }}
            className="flex items-center gap-2 border-t border-hairline p-4"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about degree rules, repeat caps, or credit requirements"
              aria-label="Ask the handbook advisor"
              className="h-10 flex-1 rounded-[8px] border border-hairline-strong bg-base px-3.5 text-sm text-ink-primary placeholder:text-ink-muted focus:border-accent focus:outline-none"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="inline-flex h-10 items-center gap-2 rounded-[8px] bg-accent px-4 text-sm font-medium text-accent-ink hover:bg-accent-hover disabled:opacity-50 transition-colors"
            >
              <Send className="h-4 w-4" strokeWidth={1.5} />
              <span>Ask</span>
            </button>
          </form>
        </div>
      </div>
    </AppShell>
  );
}
