"use client";

import React, { useState, useRef, useEffect, useCallback } from "react";
import dynamic from "next/dynamic";
import { BirthDataInput, DomainPrediction, RAGAnswer, SearchReference, ValidationResult, getBirthKey } from "@/lib/types";
import {
  askConsultationStream,
  fetchPredictions,
  fetchProactiveAlertsFull,
  acknowledgeAlerts,
  submitFeedback,
  removeFeedback,
  type AINotice,
  type ProactiveAlert,
} from "@/lib/api";
import {
  applyConsultDone,
  applyConsultInit,
  applyConsultNotice,
  applyConsultToken,
  citationLocation,
  citationReferenceNumbers,
  friendlyModelName,
} from "@/lib/consultationMessages";
import { extractOpenUIText, isOpenUIResponse } from "@/lib/openui/schemas";
import { useLanguage } from "@/context/LanguageContext";
import { useAuth } from "@/context/AuthContext";
import { formatUsageLabel } from "@/lib/authHelpers";
import { BookOpen, Send, MessageSquare, User, Bot, HelpCircle, ShieldCheck, X, Compass, Square, ArrowDown, Layers, Crown, Heart, Gem, Sun, Activity, Copy, Check, RotateCcw, ThumbsUp, ThumbsDown, AlertTriangle, GraduationCap, Baby, Plane, Bell, ChevronDown, Languages } from "lucide-react";
import { useDialogFocus } from "@/lib/useDialogFocus";

// Markdown/OpenUI parsing is heavy. Load it only when an assistant answer
// needs to render, so the consult workspace does not ship it in its first chunk.
const OpenUIMessageRenderer = dynamic(
  () => import("@/components/OpenUIMessageRenderer").then((mod) => mod.OpenUIMessageRenderer),
  {
    ssr: false,
    loading: () => (
      <div aria-hidden="true" style={{ display: "flex", flexDirection: "column", gap: "var(--space-2)" }}>
        <div className="skeleton" style={{ height: "14px", width: "70%" }} />
        <div className="skeleton" style={{ height: "14px", width: "90%" }} />
        <div className="skeleton" style={{ height: "14px", width: "40%" }} />
      </div>
    ),
  },
);

interface Message {
  id?: string;
  role: "user" | "assistant";
  text: string;
  citations?: RAGAnswer["citations"];
  references?: SearchReference[];
  validation?: ValidationResult | null;
  model?: string;
  isStreaming?: boolean;
  feedback?: "up" | "down";
  thoughtSeconds?: number;
  notice?: AINotice;
}

interface Props {
  birth?: BirthDataInput;
  initialQuestion?: string | null;
  onInitialQuestionConsumed?: () => void;
}

const SAMPLE_QUESTIONS = [
  "What does the 10th house signify for career and profession?",
  "How does Saturn in the 7th house affect marriage?",
  "What are classical results of Sun and Mercury conjunction (Budhaditya)?",
  "How does lord of 9th house in 1st house impact destiny and luck?",
  "What are the classical remedies for Sade Sati according to Parashara?",
];

const INITIAL_TEXT =
  "Namaste. I am your Mero Nakshatra Vedic Consultant, grounded in classical treatises (Brihat Parashara Hora Shastra, Phaladeepika, Saravali). Ask any astrological question in Nepali or English. Answers follow the page language.";

const INITIAL_TEXT_NE =
  "नमस्ते। म मेरो नक्षत्रको वैदिक ज्योतिषीय परामर्शदाता हुँ, जो बृहत् पराशर होरा शास्त्र, फलदीपिका र सारावली जस्ता शास्त्रीय ग्रन्थमा आधारित छ। अंग्रेजी वा नेपालीमा जुनसुकै ज्योतिषीय प्रश्न सोध्नुहोस्। उत्तर तपाईंले छानेको भाषामा आउँछ।";

const THINKING_STAGES_EN = [
  "Reading your chart...",
  "Searching the scriptures...",
  "Composing your answer...",
];

const THINKING_STAGES_NE = [
  "तपाईंको कुण्डली पढ्दैछु...",
  "शास्त्रीय ग्रन्थ खोज्दैछु...",
  "उत्तर लेख्दैछु...",
];

function isGreetingMessage(text: string): boolean {
  return text === INITIAL_TEXT || text === INITIAL_TEXT_NE;
}

const CHART_FLAG_KINDS = new Set([
  "placement_mismatch",
  "date_mismatch",
  "date_unverifiable",
  "yoga_mismatch",
  "sade_sati_mismatch",
]);

// There is no source check. Only chart consistency corrections are shown to readers.
function hasChartCorrection(validation: ValidationResult | null | undefined): boolean {
  if (!validation) return false;
  return validation.flags.some(
    (flag) => typeof flag === "object" && CHART_FLAG_KINDS.has(flag.kind)
  );
}

function newMessageId(): string {
  if (typeof crypto !== "undefined" && crypto.randomUUID) return crypto.randomUUID();
  return `m_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

// "New since last visit" alert state, stored locally per chart.
const ALERT_STATE_KEY = "nakshatra_consult_alert_state";

interface StoredAlertState {
  chartKey: string;
  lastVisit: string;
  seen: string[];
}

function alertSignature(alert: ProactiveAlert): string {
  return `${alert.kind}::${alert.title}`;
}

function loadStoredAlertState(chartKey: string): StoredAlertState | null {
  try {
    const raw = localStorage.getItem(ALERT_STATE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<StoredAlertState> | null;
    if (
      !parsed ||
      parsed.chartKey !== chartKey ||
      typeof parsed.lastVisit !== "string" ||
      !Array.isArray(parsed.seen)
    ) {
      return null;
    }
    return {
      chartKey,
      lastVisit: parsed.lastVisit,
      seen: parsed.seen.filter((item): item is string => typeof item === "string"),
    };
  } catch {
    return null;
  }
}

function saveStoredAlertState(state: StoredAlertState): void {
  try {
    localStorage.setItem(ALERT_STATE_KEY, JSON.stringify(state));
  } catch {}
}

function formatVisitTime(iso: string, lang: "en" | "ne"): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  try {
    return date.toLocaleString(lang === "ne" ? "ne-NP" : "en-GB", {
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return date.toISOString().slice(0, 16).replace("T", " ");
  }
}

const ServiceNoticeBanner: React.FC<{
  noticeCode?: string;
  isPartial: boolean;
  isNe: boolean;
  canRetry: boolean;
  onRetry: () => void;
}> = ({ noticeCode, isPartial, isNe, canRetry, onRetry }) => {
  const serviceDown = noticeCode === "service_unavailable";
  const heading = serviceDown
    ? isNe ? "AI सेवा उपलब्ध छैन" : "AI service is unavailable"
    : isNe ? "AI सेवा उपलब्ध छैन: नमुना उत्तर" : "AI service is unavailable: this is a template answer";
  const body = serviceDown
    ? isPartial
      ? isNe
        ? "उत्तर अधुरो रह्यो। यो प्रत्यक्ष AI पठन होइन। कृपया फेरि प्रयास गर्नुहोस्।"
        : "This answer is incomplete. It is not a live AI reading. Please retry."
      : isNe
        ? "कुनै प्रत्यक्ष उत्तर तयार भएन। यो त्रुटि सूचना हो, ज्योतिषीय उत्तर होइन। कनेक्सन जाँचेर फेरि प्रयास गर्नुहोस्।"
        : "No live answer was generated. This is an error notice, not an astrological reading. Check your connection and retry."
    : isNe
      ? "तलको उत्तर शास्त्रीय पाठ र कुण्डली गणनाबाट बनेको नमुना उत्तर हो। यो प्रत्यक्ष AI पठन होइन।"
      : "The answer below is a template built from classical texts and your chart data. It is not a live AI reading.";
  return (
    <div role="status" className="consult-service-notice">
      <AlertTriangle size={15} color="var(--amber)" aria-hidden="true" />
      <span className="consult-service-notice-copy">
        <strong>{heading}</strong>
        <span>{body}</span>
      </span>
      {canRetry && (
        <button type="button" className="native-btn" onClick={onRetry}>
          <RotateCcw size={12} aria-hidden="true" />
          {isNe ? "पुनः प्रयास" : "Retry"}
        </button>
      )}
    </div>
  );
};

interface ComposerProps {
  loading: boolean;
  isNe: boolean;
  placeholder: string;
  sendLabel: string;
  stopLabel: string;
  resetKey: number;
  onSend: (question: string) => void;
  onStop: () => void;
}

/**
 * The text box keeps its own state so typing never rerenders the message
 * thread (and never re-parses completed markdown/OpenUI answers).
 */
const ConsultComposer: React.FC<ComposerProps> = ({
  loading,
  isNe,
  placeholder,
  sendLabel,
  stopLabel,
  resetKey,
  onSend,
  onStop,
}) => {
  const [value, setValue] = useState("");

  useEffect(() => {
    setValue("");
  }, [resetKey]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = value.trim();
    if (!q || loading) return;
    setValue("");
    onSend(q);
  };

  return (
    <form
      onSubmit={submit}
      style={{ display: "flex", flexDirection: "column", gap: "6px", width: "100%", maxWidth: "100%", minWidth: 0 }}
    >
      <div style={{ display: "flex", gap: "var(--space-2)", width: "100%", maxWidth: "100%", minWidth: 0 }}>
        <input
          type="text"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder={placeholder}
          style={{ flex: 1, padding: "12px 16px", borderRadius: "var(--radius-md)", fontSize: "var(--type-body)", minWidth: 0 }}
          disabled={loading}
          aria-label={isNe ? "ज्योतिषीय परामर्श प्रश्न" : "Astrological consultation question"}
        />
        {loading ? (
          <button
            type="button"
            onClick={onStop}
            className="btn-danger"
            style={{
              display: "flex",
              alignItems: "center",
              gap: "6px",
              padding: "0 18px",
              height: "44px",
              borderRadius: "var(--radius-md)",
              background: "rgba(239, 68, 68, 0.15)",
              border: "1px solid rgba(239, 68, 68, 0.4)",
              color: "var(--rose, #f87171)",
              cursor: "pointer",
              fontWeight: 600,
              fontSize: "var(--type-small)",
              flexShrink: 0,
            }}
            aria-label={stopLabel}
            title={stopLabel}
          >
            <Square size={13} fill="currentColor" aria-hidden="true" />
            <span>{stopLabel}</span>
          </button>
        ) : (
          <button
            type="submit"
            disabled={!value.trim()}
            className="btn-primary"
            style={{ height: "44px", padding: "0 18px", flexShrink: 0 }}
            aria-label={sendLabel}
          >
            <Send size={16} aria-hidden="true" />
          </button>
        )}
      </div>
      <div style={{ fontSize: "var(--type-micro)", color: "var(--text-low)", lineHeight: 1.5 }}>
        {isNe
          ? "आफ्नो छानिएको भाषामा सोध्नुहोस् (नेपाली वा अंग्रेजी)। उत्तर तपाईंले छानेको भाषामा आउँछ। ज्योतिषीय मार्गदर्शन आत्मचिन्तनका लागि हो; यो चिकित्सकीय, कानुनी वा आर्थिक सल्लाह होइन।"
          : "Ask in your selected language (English or Nepali). Answers follow the page language. Astrological guidance is for reflection; it is not medical, legal, or financial advice."}
      </div>
    </form>
  );
};

export const ConsultationView: React.FC<Props> = ({
  birth,
  initialQuestion,
  onInitialQuestionConsumed,
}) => {
  const { t, lang } = useLanguage();
  const isNe = lang === "ne";
  const currentChartKey = getBirthKey(birth);
  const isNeRef = useRef(isNe);
  useEffect(() => {
    isNeRef.current = isNe;
  }, [isNe]);
  const [messages, setMessages] = useState<Message[]>([{ role: "assistant", text: isNe ? INITIAL_TEXT_NE : INITIAL_TEXT }]);
  const [composerResetKey, setComposerResetKey] = useState(0);
  const [includeChart, setIncludeChart] = useState(Boolean(birth));
  const [uiMode, setUiMode] = useState<"openui" | "markdown">("openui");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Proactive engine alerts + "new since last visit" state
  const [alerts, setAlerts] = useState<ProactiveAlert[]>([]);
  const [alertSnapshot, setAlertSnapshot] = useState<Record<string, unknown>>({});
  const [alertChartHash, setAlertChartHash] = useState("default");
  const [alertsError, setAlertsError] = useState<string | null>(null);
  const [alertsLoading, setAlertsLoading] = useState(false);
  const [alertsReloadKey, setAlertsReloadKey] = useState(0);
  const [alertsExpanded, setAlertsExpanded] = useState(false);
  const [alertState, setAlertState] = useState<StoredAlertState | null>(null);
  const [sourcePanelOpen, setSourcePanelOpen] = useState(true);

  // Gemini-style thinking indicator: rotating stage text + elapsed seconds
  // while the first token is pending, and "Thought for Xs" once done.
  const THINKING_STAGES = isNe ? THINKING_STAGES_NE : THINKING_STAGES_EN;
  const [thinkingSeconds, setThinkingSeconds] = useState(0);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const [feedbackSavedIdx, setFeedbackSavedIdx] = useState<number | null>(null);
  const thinkingTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const thinkingStartRef = useRef(0);
  const firstTokenRef = useRef(false);
  const stopThinking = () => {
    if (thinkingTimerRef.current) {
      clearInterval(thinkingTimerRef.current);
      thinkingTimerRef.current = null;
    }
  };
  const startThinking = () => {
    firstTokenRef.current = false;
    thinkingStartRef.current = Date.now();
    setThinkingSeconds(0);
    stopThinking();
    thinkingTimerRef.current = setInterval(() => {
      setThinkingSeconds(Math.floor((Date.now() - thinkingStartRef.current) / 1000));
    }, 1000);
  };

  // Sync includeChart when birth changes
  useEffect(() => {
    setIncludeChart(Boolean(birth));
  }, [birth]);

  // Hierarchical Domain Prediction State
  const [selectedDomain, setSelectedDomain] = useState<string | null>(null);
  const [predictions, setPredictions] = useState<Record<string, DomainPrediction> | null>(null);
  const [predictLoading, setPredictLoading] = useState(false);
  const [predictionsError, setPredictionsError] = useState<string | null>(null);
  const [predictionReloadKey, setPredictionReloadKey] = useState(0);

  // The greeting follows the selected page language until the chat starts.
  useEffect(() => {
    setMessages((prev) => {
      if (prev.length === 1 && prev[0].role === "assistant" && isGreetingMessage(prev[0].text)) {
        const nextText = isNe ? INITIAL_TEXT_NE : INITIAL_TEXT;
        if (prev[0].text !== nextText) return [{ ...prev[0], text: nextText }];
      }
      return prev;
    });
  }, [isNe]);

  useEffect(() => {
    setSelectedDomain(null);
    if (!birth) {
      setPredictions(null);
      setPredictionsError(null);
      return;
    }
    let cancelled = false;
    setPredictLoading(true);
    setPredictionsError(null);
    fetchPredictions(birth)
      .then((data) => {
        if (!cancelled) {
          setPredictions(data);
          setPredictionsError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setPredictions(null);
          setPredictionsError(err instanceof Error ? err.message : "Could not load life-area predictions.");
        }
      })
      .finally(() => {
        if (!cancelled) setPredictLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [birth, predictionReloadKey]);

  // Explainable "Why" Inspection Modal State
  const [inspectingMessage, setInspectingMessage] = useState<Message | null>(null);
  const inspectorDialogRef = useDialogFocus<HTMLDivElement>(
    Boolean(inspectingMessage),
    () => setInspectingMessage(null),
  );
  const { user, usage, refreshAuth, openAuthModal, openPricingModal } = useAuth();

  const sessionIdRef = useRef<string | undefined>(undefined);
  const [sessionId, setSessionId] = useState<string | null>(null);
  useEffect(() => {
    let sid = "";
    try {
      sid = localStorage.getItem("nakshatra_session_id") || "";
    } catch {}
    if (!sid) {
      sid = typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `sess_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
      try {
        localStorage.setItem("nakshatra_session_id", sid);
      } catch {}
    }
    sessionIdRef.current = sid;
    setSessionId(sid);
  }, []);

  // Load deterministic engine alerts once per session/chart. A failed call
  // only hides the strip; it never blocks the consultation.
  useEffect(() => {
    if (!birth || !sessionId) return;
    let cancelled = false;
    setAlertsLoading(true);
    setAlertsError(null);
    fetchProactiveAlertsFull(birth, sessionId)
      .then((data) => {
        if (cancelled) return;
        setAlerts(data.alerts);
        setAlertSnapshot(data.snapshot);
        setAlertChartHash(data.chart_hash || "default");
        setAlertsError(null);
        const stored = loadStoredAlertState(currentChartKey);
        if (stored) {
          setAlertState(stored);
        } else {
          // First visit for this chart: save today's alerts as the baseline,
          // so anything new on the next visit is marked "New since last visit".
          const baseline: StoredAlertState = {
            chartKey: currentChartKey,
            lastVisit: new Date().toISOString(),
            seen: data.alerts.map(alertSignature),
          };
          saveStoredAlertState(baseline);
          setAlertState(baseline);
        }
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setAlertsError(err instanceof Error && err.message ? err.message : "unavailable");
      })
      .finally(() => {
        if (!cancelled) setAlertsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [birth, sessionId, currentChartKey, alertsReloadKey]);

  // Auto-scroll & streaming abort refs
  const threadEndRef = useRef<HTMLDivElement>(null);
  const chatContainerRef = useRef<HTMLDivElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const userScrolledUpRef = useRef(false);
  const [showScrollBottom, setShowScrollBottom] = useState(false);

  // Restore messages from localStorage on client mount or reset if chart changed
  const isHydratedRef = useRef(false);

  useEffect(() => {
    try {
      const savedChartKey = localStorage.getItem("nakshatra_consult_chart_key");
      if (savedChartKey && savedChartKey !== currentChartKey) {
        // Chart changed: reset consultation chat and remove previous messages
        localStorage.removeItem("nakshatra_consultation_messages");
        localStorage.setItem("nakshatra_consult_chart_key", currentChartKey);
        setMessages([
          { role: "assistant", text: isNeRef.current ? INITIAL_TEXT_NE : INITIAL_TEXT },
        ]);
        setComposerResetKey((n) => n + 1);
        setError(null);
        setSelectedDomain(null);
      } else {
        localStorage.setItem("nakshatra_consult_chart_key", currentChartKey);
        const saved = localStorage.getItem("nakshatra_consultation_messages");
        if (saved) {
          const parsed = JSON.parse(saved);
          if (Array.isArray(parsed) && parsed.length > 0) {
            setMessages(parsed.map((m: Message) => ({ ...m, isStreaming: false })));
          }
        }
      }
    } catch {}
    // Delay enabling persistence until state update has rendered
    const timer = setTimeout(() => {
      isHydratedRef.current = true;
    }, 50);
    return () => clearTimeout(timer);
  }, [currentChartKey]);

  // Persist messages to localStorage when streaming finishes
  useEffect(() => {
    if (!isHydratedRef.current) return;
    const isOnlyInitial = messages.length === 1 && isGreetingMessage(messages[0].text);
    const hasStreaming = messages.some((m) => m.isStreaming);
    if (!hasStreaming) {
      if (isOnlyInitial) {
        try {
          localStorage.removeItem("nakshatra_consultation_messages");
        } catch {}
      } else if (messages.length > 0) {
        try {
          localStorage.setItem("nakshatra_consultation_messages", JSON.stringify(messages));
          localStorage.setItem("nakshatra_consult_chart_key", currentChartKey);
        } catch {}
      }
    }
  }, [messages, currentChartKey]);

  const handleClearChat = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    stopThinking();
    setLoading(false);
    setMessages([{ role: "assistant", text: isNe ? INITIAL_TEXT_NE : INITIAL_TEXT }]);
    setComposerResetKey((n) => n + 1);
    setError(null);
    try {
      localStorage.removeItem("nakshatra_consultation_messages");
    } catch {}
  };

  const handleScroll = () => {
    const el = chatContainerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    const isUp = distanceFromBottom > 60;
    userScrolledUpRef.current = isUp;
    setShowScrollBottom(isUp);
  };

  const scrollToBottom = (force = false) => {
    const el = chatContainerRef.current;
    if (!el) return;
    if (force || !userScrolledUpRef.current) {
      el.scrollTop = el.scrollHeight;
    }
  };

  useEffect(() => {
    scrollToBottom(false);
  }, [messages]);

  useEffect(() => {
    return () => {
      abortControllerRef.current?.abort();
      stopThinking();
    };
  }, []);

  const handleSendRef = useRef<(q?: string) => void>(() => {});

  const handleStop = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    stopThinking();
    setLoading(false);
    setMessages((prev) => {
      const updated = [...prev];
      const last = updated[updated.length - 1];
      if (last && last.role === "assistant") {
        updated[updated.length - 1] = {
          ...last,
          isStreaming: false,
          text: last.text ? last.text + "\n\n*[Consultation response stopped by user]*" : "*[Consultation response stopped by user]*",
        };
      }
      return updated;
    });
  };

  const handleSend = async (questionText?: string, historyBase?: Message[]) => {
    const q = (questionText || "").trim();
    if (!q || loading) return;

    setError(null);
    setLoading(true);
    userScrolledUpRef.current = false;
    setShowScrollBottom(false);
    startThinking();

    const baseMessages = historyBase ?? messages;
    // Build chat history from previous messages (exclude initial welcome, last 10 exchanges).
    // OpenUI answers go back as plain text so raw program code never enters the prompt.
    const chatHistory = baseMessages
      .filter((m) => m.text && !isGreetingMessage(m.text))
      .slice(-10)
      .map((m) => ({
        role: m.role,
        content:
          m.role === "assistant" && isOpenUIResponse(m.text)
            ? extractOpenUIText(m.text)
            : m.text,
      }));

    setMessages((prev) => [
      ...(historyBase ?? prev),
      { id: newMessageId(), role: "user", text: q },
      { id: newMessageId(), role: "assistant", text: "", isStreaming: true },
    ]);

    setTimeout(() => scrollToBottom(true), 50);

    const controller = new AbortController();
    abortControllerRef.current = controller;
    // Give up after 3 minutes instead of hanging forever when the backend is dead.
    const timeoutSignal = AbortSignal.timeout(180000);
    const combinedSignal = AbortSignal.any([controller.signal, timeoutSignal]);

    const appendError = (errMsg: string) => {
      if (!controller.signal.aborted) {
        setError(errMsg);
      }
      setMessages((prev) => {
        const updated = [...prev];
        const last = updated[updated.length - 1];
        if (last && last.role === "assistant") {
          const isOffline = /failed to fetch|networkerror|load failed|network request failed|connection refused/i.test(errMsg);
          const errorHelp = timeoutSignal.aborted
            ? `\n\n**Consultation Timed Out**\n\nThe AI service did not answer within 3 minutes. This is not a live reading. No complete answer was generated. Please retry.`
            : isOffline
            ? `\n\n**Backend Unreachable**\n\nThe AI service could not be reached. This is not a live reading. No complete answer was generated. Check your connection and retry.`
            : `\n\n**Consultation Error**: ${errMsg}`;
          updated[updated.length - 1] = {
            ...last,
            text: last.text ? last.text + errorHelp : errorHelp.trim(),
            isStreaming: false,
            notice: { code: "service_unavailable", message: errMsg || "Consultation error" },
          };
        }
        return updated;
      });
      setLoading(false);
      abortControllerRef.current = null;
    };

    try {
      await askConsultationStream(
        q,
        {
          onInit: (initData) => {
            setMessages((prev) => applyConsultInit(prev, initData));
          },
          onToken: (token) => {
            firstTokenRef.current = true;
            setMessages((prev) => applyConsultToken(prev, token));
          },
          onNotice: (notice) => {
            setMessages((prev) => applyConsultNotice(prev, notice));
          },
          onDone: (doneData) => {
            setMessages((prev) => applyConsultDone(prev, doneData));
            const secs = Math.round((Date.now() - thinkingStartRef.current) / 1000);
            setMessages((prev) => {
              const updated = [...prev];
              const last = updated[updated.length - 1];
              if (last && last.role === "assistant") {
                updated[updated.length - 1] = { ...last, thoughtSeconds: secs };
              }
              return updated;
            });
            setLoading(false);
            abortControllerRef.current = null;
          },
          onError: (errMsg) => {
            appendError(errMsg);
          },
        },
        includeChart ? birth : undefined,
        4,
        combinedSignal,
        lang,
        uiMode,
        chatHistory,
        sessionIdRef.current
      );
      // The stream layer swallows aborts, so a timeout surfaces here, not in onError.
      if (timeoutSignal.aborted && !controller.signal.aborted) {
        appendError("Consultation timed out");
      }
    } catch (e: unknown) {
      const err = e as Error & { status?: number; code?: string };
      if (err.status === 429) {
        appendError(err.message);
        // A throttle (rate limit) is not a quota problem: show the message only.
        if (err.code !== "rate_limited") {
          if (user) {
            openPricingModal();
          } else {
            openAuthModal();
          }
        }
      } else if (err.name !== "AbortError" && !controller.signal.aborted) {
        appendError(err.message);
      } else if (timeoutSignal.aborted && !controller.signal.aborted) {
        appendError("Consultation timed out");
      }
    } finally {
      stopThinking();
      setLoading(false);
      abortControllerRef.current = null;
      refreshAuth();
    }
  };

  useEffect(() => {
    handleSendRef.current = handleSend;
  });

  // Stable callbacks for memoized/lazy children: read the latest handlers
  // through refs so typing or a new render does not invalidate them.
  const loadingRef = useRef(loading);
  useEffect(() => {
    loadingRef.current = loading;
  }, [loading]);
  const handleRegenerate = () => {
    if (loading) return;
    let lastUserIdx = -1;
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      if (messages[i].role === "user") {
        lastUserIdx = i;
        break;
      }
    }
    if (lastUserIdx < 0) return;
    const question = messages[lastUserIdx].text;
    const historyBase = messages.slice(0, lastUserIdx);
    void handleSend(question, historyBase);
  };

  const handleFollowUp = useCallback((followUp: string) => {
    if (!loadingRef.current) handleSendRef.current(followUp);
  }, []);
  const handleComposerSend = useCallback((question: string) => {
    void handleSendRef.current(question);
  }, []);

  useEffect(() => {
    const trimmed = initialQuestion?.trim();
    if (!trimmed) return;
    onInitialQuestionConsumed?.();
    handleSendRef.current(trimmed);
  }, [initialQuestion, onInitialQuestionConsumed]);

  const handleMarkAlertsRead = () => {
    if (alerts.length === 0) return;
    const next: StoredAlertState = {
      chartKey: currentChartKey,
      lastVisit: new Date().toISOString(),
      seen: alerts.map(alertSignature),
    };
    saveStoredAlertState(next);
    setAlertState(next);
    if (sessionId) {
      acknowledgeAlerts(sessionId, alertChartHash, alertSnapshot).catch(() => {});
    }
  };

  const hasUserQuestion = messages.some((m) => m.role === "user");
  const completedAssistants = messages.filter(
    (m) =>
      m.role === "assistant" &&
      !m.isStreaming &&
      m.text.trim().length > 0 &&
      !isGreetingMessage(m.text)
  );
  // The greeting has no sources; the panel appears once there is a real answer to cite.
  const latestAssistant =
    completedAssistants.length > 0 ? completedAssistants[completedAssistants.length - 1] : null;
  const latestCitations = latestAssistant?.citations ?? [];
  const latestReferenceNumbers = latestAssistant ? citationReferenceNumbers(latestAssistant) : [];
  const inspectingRefNumbers = inspectingMessage ? citationReferenceNumbers(inspectingMessage) : [];
  const seenAlertSignatures = new Set(alertState?.seen ?? []);
  const newAlertCount = alerts.reduce(
    (count, alert) => (seenAlertSignatures.has(alertSignature(alert)) ? count : count + 1),
    0
  );
  const visibleAlerts = alertsExpanded ? alerts : alerts.slice(0, 2);
  const sampleQuestions =
    t.consultation.samples && t.consultation.samples.length > 0
      ? t.consultation.samples
      : SAMPLE_QUESTIONS;

  const handleFeedback = (msg: Message, idx: number, rating: "up" | "down") => {
    const next = msg.feedback === rating ? undefined : rating;
    setMessages((prev) => prev.map((m, i) => (i === idx ? { ...m, feedback: next } : m)));
    const messageId = msg.id || `${currentChartKey}:${idx}`;
    if (next) {
      setFeedbackSavedIdx(idx);
      setTimeout(() => setFeedbackSavedIdx((cur) => (cur === idx ? null : cur)), 2500);
      submitFeedback({ message_id: messageId, rating: next, model: msg.model ?? null }).catch(() => {});
    } else {
      setFeedbackSavedIdx(null);
      removeFeedback(messageId).catch(() => {});
    }
  };

  return (
    <div className="consult-page" style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)", maxWidth: "1180px", margin: "0 auto", width: "100%", minWidth: 0 }}>
      {/* Consultation Header Banner */}
      <div className="card consult-header-card" style={{ padding: "var(--space-4) var(--space-5)", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "var(--space-3)" }}>
        <div>
          <h2 style={{ fontSize: "var(--type-heading)", fontWeight: 700, display: "flex", alignItems: "center", gap: "var(--space-2)", color: "var(--text-high)" }}>
            <BookOpen size={18} color="var(--gold-vivid)" aria-hidden="true" />
            {t.consultation.title}
          </h2>
          <p style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", marginTop: "2px" }}>
            {t.consultation.subtitle}
          </p>
          <p style={{ fontSize: "var(--type-micro)", color: "var(--text-low)", marginTop: "4px", maxWidth: "62ch", lineHeight: 1.5 }}>
            {t.consultation.disclaimer}{" "}
            {isNe
              ? "यो चिकित्सकीय, कानुनी वा आर्थिक सल्लाहको विकल्प होइन।"
              : "This is not a substitute for medical, legal, or financial advice."}
          </p>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "var(--space-3)", flexWrap: "wrap" }}>
          {/* Privacy badge */}
          <div style={{ display: "flex", alignItems: "center", gap: "var(--space-1)", fontSize: "var(--type-micro)", color: "var(--cyan-vivid)", background: "var(--cyan-dim)", padding: "3px 8px", borderRadius: "var(--radius-sm)", border: "1px solid rgba(56, 189, 248, 0.25)" }}>
            <ShieldCheck size={13} aria-hidden="true" />
            <span>{lang === "ne" ? "कुराकानी यहीँ यन्त्रमा सुरक्षित" : "Chat saved on this device"}</span>
          </div>

          {messages.length > 1 && (
            <button
              type="button"
              onClick={handleClearChat}
              className="chip"
              style={{ fontSize: "var(--type-micro)" }}
              aria-label={isNe ? "परामर्श कुराकानी सफा गर्नुहोस्" : "Reset consultation chat history"}
            >
              {lang === "ne" ? "नयाँ कुराकानी" : "Reset Chat"}
            </button>
          )}

          {birth && (
            <button
              type="button"
              onClick={() => setIncludeChart(!includeChart)}
              className={`chip${includeChart ? " active" : ""}`}
              aria-pressed={includeChart}
              aria-label={lang === "ne" ? "कुण्डली सन्दर्भ सक्रिय वा बन्द गर्नुहोस्" : "Toggle natal chart context"}
            >
              <Compass size={13} color={includeChart ? "var(--gold-vivid)" : "var(--text-mid)"} aria-hidden="true" />
              <span>{lang === "ne" ? `कुण्डली सन्दर्भ: ${includeChart ? "सक्रिय" : "बन्द"}` : `Chart Context: ${includeChart ? "Active" : "Off"}`}</span>
            </button>
          )}

          <button
            type="button"
            onClick={() => setUiMode(uiMode === "openui" ? "markdown" : "openui")}
            className={`chip${uiMode === "openui" ? " active" : ""}`}
            aria-pressed={uiMode === "openui"}
            aria-label={isNe ? "इन्टरयाक्टिभ कार्ड सक्रिय वा बन्द गर्नुहोस्" : "Toggle OpenUI Interactive Cards"}
          >
            <Layers size={13} color={uiMode === "openui" ? "var(--gold-vivid)" : "var(--text-mid)"} aria-hidden="true" />
            <span>
              {uiMode === "openui"
                ? (lang === "ne" ? "इन्टरयाक्टिभ कार्ड: सक्रिय" : "Interactive UI: On")
                : (lang === "ne" ? "सादा पाठ मोड" : "Text Mode")}
            </span>
          </button>
        </div>
      </div>

      {/* Language note + session state: both always visible, even before a chart. */}
      <div className="consult-meta-bar">
        <span className="consult-language-note">
          <Languages size={13} aria-hidden="true" />
          <span>
            {isNe ? (
              <><strong>भाषा:</strong> उत्तर तपाईंले छानेको भाषामा आउँछ: नेपाली वा अंग्रेजी।</>
            ) : (
              <><strong>Language:</strong> Answers follow the page language: English or Nepali.</>
            )}
          </span>
        </span>
        {sessionId && (
          <span
            className="consult-session-chip"
            title={isNe ? `सत्र आईडी: ${sessionId}` : `Session ID: ${sessionId}`}
          >
            <Activity size={12} aria-hidden="true" />
            <span>{isNe ? "सत्र सक्रिय · यही उपकरणमा सुरक्षित" : "Session active · saved on this device"}</span>
            <code>#{sessionId.slice(0, 8)}</code>
          </span>
        )}
      </div>

      {/* Proactive engine alerts, with "new since last visit" state. */}
      {alerts.length > 0 && (
        <section
          className="card consult-alert-strip"
          aria-label={isNe ? "सक्रिय ज्योतिषीय सूचनाहरू" : "Proactive astrology alerts"}
          aria-busy={alertsLoading || undefined}
        >
          <div className="consult-alert-head">
            <span className="consult-alert-title">
              <Bell size={14} color="var(--gold-vivid)" aria-hidden="true" />
              <span>{isNe ? "सक्रिय सूचनाहरू" : "Proactive alerts"}</span>
              {newAlertCount > 0 && (
                <span className="badge badge-gold">
                  {isNe ? `${newAlertCount} नयाँ` : `${newAlertCount} new`}
                </span>
              )}
            </span>
            <div className="consult-alert-actions">
              {alerts.length > 2 && (
                <button
                  type="button"
                  className="native-btn"
                  aria-expanded={alertsExpanded}
                  onClick={() => setAlertsExpanded((v) => !v)}
                >
                  {alertsExpanded
                    ? isNe ? "कम देखाउनुहोस्" : "Show fewer"
                    : isNe ? `सबै हेर्नुहोस् (${alerts.length})` : `Show all (${alerts.length})`}
                </button>
              )}
              {newAlertCount > 0 && (
                <button
                  type="button"
                  className="native-btn native-btn-accent"
                  onClick={handleMarkAlertsRead}
                >
                  <Check size={12} aria-hidden="true" />
                  {isNe ? "पढियो भनी चिन्ह लगाउनुहोस्" : "Mark as read"}
                </button>
              )}
            </div>
          </div>
          <ul className="consult-alert-list">
            {visibleAlerts.map((alert) => {
              const isNew = !seenAlertSignatures.has(alertSignature(alert));
              return (
                <li key={alertSignature(alert)} className="consult-alert-item">
                  <div className="consult-alert-item-head">
                    <strong>{alert.title}</strong>
                    {isNew && (
                      <span className="badge badge-gold">
                        {isNe ? "पछिल्लो पटक हेरेपछि नयाँ" : "New since last visit"}
                      </span>
                    )}
                  </div>
                  <p>{alert.detail}</p>
                </li>
              );
            })}
          </ul>
          {alertState?.lastVisit && (
            <p className="consult-alert-meta">
              {isNe
                ? `पछिल्लो पटक हेरेको: ${formatVisitTime(alertState.lastVisit, lang)}`
                : `Last read: ${formatVisitTime(alertState.lastVisit, lang)}`}
            </p>
          )}
        </section>
      )}
      {alertsError && alerts.length === 0 && (
        <div className="consult-alert-error-row" role="status">
          <span>
            {isNe
              ? "सूचनाहरू अहिले उपलब्ध छैनन्। परामर्श अझै प्रयोग गर्न सकिन्छ।"
              : "Alerts are unavailable right now. The consultation still works."}
          </span>
          <button
            type="button"
            className="native-btn"
            onClick={() => setAlertsReloadKey((k) => k + 1)}
          >
            <RotateCcw size={12} aria-hidden="true" />
            {isNe ? "पुनः प्रयास" : "Retry"}
          </button>
        </div>
      )}

      {/* 5-Step Hierarchical Prediction Domain Selector */}
      {birth && (
        <div className="card consult-domains-card" style={{ padding: "var(--space-3) var(--space-4)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "var(--space-2)", flexWrap: "wrap", gap: "var(--space-2)" }}>
            <span style={{ fontSize: "var(--type-micro)", fontWeight: 700, color: "var(--gold-vivid)", textTransform: "uppercase", letterSpacing: "0.06em", display: "flex", alignItems: "center", gap: "6px" }}>
              <Compass size={13} aria-hidden="true" />
              {lang === "ne" ? "शास्त्रीय वैदिक फलादेश (स्वीस एफिमरिस आधार)" : "Hierarchical Vedic Predictions (Deterministic Ground Truth)"}
            </span>
            {predictLoading && (
              <span style={{ fontSize: "var(--type-micro)", color: "var(--text-low)" }}>{lang === "ne" ? "योग तथा गोचर गणना गरिँदैछ..." : "Calculating yogas & transits..."}</span>
            )}
          </div>
          {/* Pills wrap instead of scrolling sideways: every domain is
              visible without horizontal scrolling. */}
          <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap", maxWidth: "100%", width: "100%", minWidth: 0 }}>
            {[
              { id: "all", label: lang === "ne" ? "समग्र सारांश" : "Overview", icon: <Compass size={13} aria-hidden="true" /> },
              { id: "career", label: lang === "ne" ? "करियर तथा पदप्रतिष्ठा" : "Career & Status", icon: <Crown size={13} aria-hidden="true" /> },
              { id: "relationship", label: lang === "ne" ? "विवाह तथा सम्बन्ध" : "Marriage & Love", icon: <Heart size={13} aria-hidden="true" /> },
              { id: "wealth", label: lang === "ne" ? "धन तथा आर्थिक स्थिति" : "Wealth & Dhana", icon: <Gem size={13} aria-hidden="true" /> },
              { id: "education", label: lang === "ne" ? "शिक्षा तथा विद्या" : "Education & Learning", icon: <GraduationCap size={13} aria-hidden="true" /> },
              { id: "children", label: lang === "ne" ? "सन्तान तथा सृजन" : "Children & Creativity", icon: <Baby size={13} aria-hidden="true" /> },
              { id: "foreign_travel", label: lang === "ne" ? "विदेश यात्रा तथा बसाइँ" : "Foreign Travel & Settlement", icon: <Plane size={13} aria-hidden="true" /> },
              { id: "spiritual_dharma", label: lang === "ne" ? "आध्यात्म तथा धर्म" : "Spiritual Dharma", icon: <Sun size={13} aria-hidden="true" /> },
              { id: "health", label: lang === "ne" ? "आरोग्य तथा आयु" : "Vitality & Ayur", icon: <Activity size={13} aria-hidden="true" /> },
            ].map((d) => {
              const isActive = selectedDomain === (d.id === "all" ? null : d.id);
              const pred = predictions && d.id !== "all" ? predictions[d.id] : null;
              return (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => setSelectedDomain(d.id === "all" ? null : d.id)}
                  className={`chip${isActive ? " active" : ""}`}
                  style={{
                    fontSize: "var(--type-micro)",
                    display: "flex",
                    alignItems: "center",
                    gap: "6px",
                    flexShrink: 0,
                  }}
                >
                  <span>{d.icon}</span>
                  <span>{d.label}</span>
                  {pred && (
                    <span
                      style={{
                        fontSize: "var(--type-micro)",
                        padding: "2px 6px",
                        borderRadius: "8px",
                        fontWeight: 600,
                        background:
                          pred.promise_tier === "Exceptional" || pred.promise_tier === "Favorable"
                            ? "var(--emerald-dim)"
                            : pred.promise_tier === "Mixed"
                            ? "var(--amber-dim)"
                            : "var(--rose-dim)",
                        color:
                          pred.promise_tier === "Exceptional" || pred.promise_tier === "Favorable"
                            ? "var(--emerald)"
                            : pred.promise_tier === "Mixed"
                            ? "var(--amber)"
                            : "var(--rose)",
                      }}
                    >
                      {pred.promise_tier}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          {predictionsError && (
            <div
              role="alert"
              style={{
                marginTop: "var(--space-3)",
                padding: "var(--space-3)",
                borderRadius: "var(--radius-sm)",
                border: "1px solid var(--rose)",
                background: "var(--rose-dim, var(--bg-subtle))",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "var(--space-3)",
                flexWrap: "wrap",
                fontSize: "var(--type-micro)",
                color: "var(--text-high)",
              }}
            >
              <span>
                {isNe ? "जीवन क्षेत्रको फलादेश लोड हुन सकेन: " : "Life-area predictions could not be loaded: "}
                {predictionsError}
              </span>
              <button
                type="button"
                className="native-btn"
                onClick={() => setPredictionReloadKey((k) => k + 1)}
              >
                {isNe ? "पुनः प्रयास" : "Retry"}
              </button>
            </div>
          )}

          {!selectedDomain && predictions && !predictLoading && (
            <div
              style={{
                marginTop: "var(--space-3)",
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))",
                gap: "var(--space-2)",
              }}
            >
              {Object.entries(predictions).map(([domainKey, pred]) => {
                const favorable = pred.promise_tier === "Exceptional" || pred.promise_tier === "Favorable";
                return (
                  <button
                    key={domainKey}
                    type="button"
                    onClick={() => setSelectedDomain(domainKey)}
                    style={{
                      textAlign: "left",
                      cursor: "pointer",
                      padding: "var(--space-3)",
                      borderRadius: "var(--radius-sm)",
                      border: "1px solid var(--border-subtle)",
                      background: "var(--bg-input)",
                      display: "flex",
                      flexDirection: "column",
                      gap: "4px",
                    }}
                  >
                    <span style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "var(--space-2)", width: "100%" }}>
                      <strong style={{ fontSize: "var(--type-micro)", color: "var(--text-high)", textTransform: "capitalize" }}>
                        {(pred.domain || domainKey).replace("_", " ")}
                      </strong>
                      <span
                        style={{
                          fontSize: "var(--type-micro)",
                          padding: "1px 6px",
                          borderRadius: "8px",
                          fontWeight: 600,
                          background: favorable ? "var(--emerald-dim)" : pred.promise_tier === "Mixed" ? "var(--amber-dim)" : "var(--rose-dim)",
                          color: favorable ? "var(--emerald)" : pred.promise_tier === "Mixed" ? "var(--amber)" : "var(--rose)",
                        }}
                      >
                        {pred.promise_tier}
                      </span>
                    </span>
                    <span style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", lineHeight: 1.45 }}>
                      {pred.key_verdict}
                    </span>
                  </button>
                );
              })}
            </div>
          )}

          {!selectedDomain && !predictions && !predictLoading && !predictionsError && (
            <p style={{ marginTop: "var(--space-3)", fontSize: "var(--type-micro)", color: "var(--text-mid)" }}>
              {isNe
                ? "कुनै क्षेत्र छान्नुहोस् वा माथिको समग्र सारांशमा फर्कनुहोस्।"
                : "Choose a life area above to see its verdict, or ask a question below."}
            </p>
          )}

          {/* Active Domain Detailed Prediction Card */}
          {selectedDomain && predictions && predictions[selectedDomain] && (
            <div
              style={{
                marginTop: "var(--space-3)",
                padding: "var(--space-4)",
                background: "var(--bg-input)",
                border: "1px solid var(--gold-border)",
                borderRadius: "var(--radius-md)",
                display: "flex",
                flexDirection: "column",
                gap: "var(--space-3)",
              }}
            >
              {/* Verdict header */}
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "var(--space-2)" }}>
                <div>
                  <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
                    <h3 style={{ fontSize: "var(--type-body)", fontWeight: 700, color: "var(--gold-vivid)", textTransform: "capitalize" }}>
                      {predictions[selectedDomain].domain.replace("_", " ")} {t.consultation.domainVerdict}
                    </h3>
                    <span
                      className="chip"
                      style={{
                        fontSize: "var(--type-micro)",
                        padding: "2px 8px",
                        fontWeight: 700,
                        borderColor: "var(--gold-vivid)",
                        color: "var(--gold-vivid)",
                      }}
                    >
                      {t.consultation.tier}: {predictions[selectedDomain].promise_tier}
                    </span>
                  </div>
                  <p style={{ fontSize: "var(--type-small)", color: "var(--text-high)", marginTop: "4px", fontStyle: "italic", borderLeft: "2px solid var(--gold-vivid)", paddingLeft: "8px" }}>
                    &ldquo;{predictions[selectedDomain].key_verdict}&rdquo;
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => handleSend(
                    lang === "ne"
                      ? `${t.consultation.askDomainPrompt} ${predictions[selectedDomain].domain.replace("_", " ")} योग र दशा समयबारे फलादेश गर्नुहोस्।`
                      : `Based on Maharishi Parashara's classical rules, synthesize my ${predictions[selectedDomain].domain.replace("_", " ")} promise and operating dasha timing.`
                  )}
                  className="chip active"
                  style={{ fontSize: "var(--type-micro)", flexShrink: 0 }}
                >
                  <MessageSquare size={12} color="var(--gold-vivid)" aria-hidden="true" />
                  <span>{lang === "ne" ? "यसबारे AI ज्योतिषीसँग परामर्श गर्नुहोस्" : "Ask the AI astrologer about this"}</span>
                </button>
              </div>

              {/* 5-Step breakdown grid */}
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))",
                  gap: "var(--space-3)",
                  fontSize: "var(--type-micro)",
                }}
              >
                <div style={{ background: "var(--bg-subtle)", padding: "var(--space-2) var(--space-3)", borderRadius: "var(--radius-sm)", border: "1px solid var(--border-subtle)" }}>
                  <strong style={{ color: "var(--cyan-vivid)", display: "block", marginBottom: "2px" }}>{t.consultation.natalPromise}</strong>
                  <span style={{ color: "var(--text-mid)" }}>{predictions[selectedDomain].promise_summary}</span>
                </div>
                <div style={{ background: "var(--bg-subtle)", padding: "var(--space-2) var(--space-3)", borderRadius: "var(--radius-sm)", border: "1px solid var(--border-subtle)" }}>
                  <strong style={{ color: "var(--cyan-vivid)", display: "block", marginBottom: "2px" }}>{t.consultation.vargaConfirmation}</strong>
                  <span style={{ color: "var(--text-mid)" }}>{predictions[selectedDomain].varga_confirmation}</span>
                </div>
                <div style={{ background: "var(--bg-subtle)", padding: "var(--space-2) var(--space-3)", borderRadius: "var(--radius-sm)", border: "1px solid var(--border-subtle)" }}>
                  <strong style={{ color: "var(--gold-vivid)", display: "block", marginBottom: "2px" }}>{t.consultation.dashaTrigger}</strong>
                  <span style={{ color: "var(--text-mid)" }}>{predictions[selectedDomain].dasha_timing}</span>
                </div>
                <div style={{ background: "var(--bg-subtle)", padding: "var(--space-2) var(--space-3)", borderRadius: "var(--radius-sm)", border: "1px solid var(--border-subtle)" }}>
                  <strong style={{ color: "var(--gold-vivid)", display: "block", marginBottom: "2px" }}>{t.consultation.gocharTransits}</strong>
                  <span style={{ color: "var(--text-mid)" }}>{predictions[selectedDomain].active_transits.join(" ")}</span>
                </div>
              </div>

              {/* Basis row: lets an astrologer verify which chart factors produced the verdict */}
              <div
                aria-label={isNe ? "फलादेशको आधार" : "Prediction basis"}
                style={{
                  display: "flex",
                  flexWrap: "wrap",
                  gap: "var(--space-2) var(--space-4)",
                  padding: "var(--space-2) var(--space-3)",
                  borderRadius: "var(--radius-sm)",
                  border: "1px dashed var(--border-subtle)",
                  background: "var(--bg-subtle)",
                  fontSize: "var(--type-micro)",
                  color: "var(--text-mid)",
                }}
              >
                <span>
                  <strong style={{ color: "var(--text-low)", textTransform: "uppercase" }}>{isNe ? "भाव: " : "Houses: "}</strong>
                  {(predictions[selectedDomain].primary_houses || []).length > 0
                    ? predictions[selectedDomain].primary_houses.map((h) => `H${h}`).join(", ")
                    : "Not available"}
                </span>
                <span>
                  <strong style={{ color: "var(--text-low)", textTransform: "uppercase" }}>{isNe ? "भावेश: " : "Lords: "}</strong>
                  {(predictions[selectedDomain].primary_lords || []).join(", ") || "Not available"}
                </span>
                <span>
                  <strong style={{ color: "var(--text-low)", textTransform: "uppercase" }}>{isNe ? "कारक: " : "Karakas: "}</strong>
                  {(predictions[selectedDomain].karakas || []).join(", ") || "Not available"}
                </span>
                <span>
                  <strong style={{ color: "var(--text-low)", textTransform: "uppercase" }}>{isNe ? "अंक: " : "Score: "}</strong>
                  {typeof predictions[selectedDomain].score === "number" ? predictions[selectedDomain].score : "Not available"}
                </span>
                {(predictions[selectedDomain].active_yogas || []).length > 0 && (
                  <span>
                    <strong style={{ color: "var(--text-low)", textTransform: "uppercase" }}>{isNe ? "सक्रिय योग: " : "Active yogas: "}</strong>
                    {(predictions[selectedDomain].active_yogas || []).join(", ")}
                  </span>
                )}
              </div>

              {/* Citations & Remedies strip */}
              <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "var(--space-2)", borderTop: "1px solid var(--border-subtle)", paddingTop: "var(--space-2)", fontSize: "var(--type-micro)" }}>
                <div>
                  <span style={{ color: "var(--text-low)", textTransform: "uppercase", fontWeight: 600 }}>{t.consultation.scripturalAuthorities} </span>
                  <span style={{ color: "var(--text-mid)" }}>{predictions[selectedDomain].classical_citations.join(" • ")}</span>
                </div>
                <div>
                  <span style={{ color: "var(--text-low)", textTransform: "uppercase", fontWeight: 600 }}>{t.consultation.recommendedRemedies} </span>
                  <span style={{ color: "var(--text-mid)" }}>{predictions[selectedDomain].remedies.join(" • ")}</span>
                </div>
              </div>

              {(selectedDomain === "health" || selectedDomain === "wealth") && (
                <div
                  style={{
                    fontSize: "var(--type-micro)",
                    color: "var(--text-mid)",
                    borderTop: "1px solid var(--border-subtle)",
                    paddingTop: "var(--space-2)",
                    lineHeight: 1.5,
                  }}
                >
                  {selectedDomain === "health"
                    ? (isNe
                        ? "सूचना: यो ज्योतिषीय मार्गदर्शन मात्र हो, चिकित्सकीय सल्लाह वा निदान होइन। स्वास्थ्य समस्याका लागि योग्य चिकित्सकसँग परामर्श लिनुहोस्।"
                        : "Note: this is astrological guidance only, not medical advice or a diagnosis. For any health concern, consult a qualified doctor.")
                    : (isNe
                        ? "सूचना: यो ज्योतिषीय मार्गदर्शन मात्र हो, आर्थिक सल्लाह होइन। लगानी वा ठूला आर्थिक निर्णयअघि योग्य सल्लाहकारसँग परामर्श लिनुहोस्।"
                        : "Note: this is astrological guidance only, not financial advice. Consult a qualified financial adviser before investment or money decisions.")}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Starter questions: visible until the reader asks something. */}
      {!hasUserQuestion && (
        <section className="card consult-starters" aria-labelledby="consult-starters-title">
          <div className="consult-starters-head">
            <h3 id="consult-starters-title" className="consult-starters-title">
              <HelpCircle size={14} color="var(--gold-vivid)" aria-hidden="true" />
              {isNe ? "प्रश्नबाट सुरु गर्नुहोस्" : "Start with a question"}
            </h3>
            <p className="consult-starters-hint">
              {isNe
                ? "एउटा तयार प्रश्न छान्नुहोस्, वा तल आफ्नै प्रश्न लेख्नुहोस्।"
                : "Pick a starter question, or type your own below."}
            </p>
          </div>
          <div
            className="consult-starters-grid"
            role="group"
            aria-label={isNe ? "नमुना प्रश्नहरू" : "Starter questions"}
          >
            {sampleQuestions.map((q, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => handleSend(q)}
                disabled={loading}
                className="consult-starter-chip"
                aria-label={isNe ? `प्रश्न सोध्नुहोस्: ${q}` : `Ask question: ${q}`}
              >
                <MessageSquare size={13} aria-hidden="true" />
                <span>{q}</span>
              </button>
            ))}
          </div>
        </section>
      )}

      {usage && (
        <div
          className="consult-usage"
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: "var(--space-2)",
            padding: "var(--space-2) var(--space-3)",
            borderRadius: "var(--radius-sm)",
            border: "1px solid var(--gold-border)",
            background: "var(--bg-subtle)",
            fontSize: "var(--type-micro)",
            color: "var(--text-mid)",
          }}
        >
          <span>{formatUsageLabel(usage)}</span>
          <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
            {!user && (
              <button type="button" onClick={openAuthModal} className="native-btn">
                Sign in for 5/day free
              </button>
            )}
            {usage.tier !== "pro" && (
              <button type="button" onClick={openPricingModal} className="native-btn native-btn-accent">
                Upgrade to Pro
              </button>
            )}
          </div>
        </div>
      )}

      <div className="consult-layout">
        <div className="consult-thread-col">
      {/* Chat Messages Log */}
      <div
        ref={chatContainerRef}
        onScroll={handleScroll}
        className="card consult-thread"
        style={{
          position: "relative",
          // Tall enough to fill the viewport instead of leaving half the
          // page blank below a short conversation.
          minHeight: "min(52vh, 520px)",
          maxHeight: "min(66vh, 680px)",
          overflowY: "auto",
          padding: "var(--space-5)",
          display: "flex",
          flexDirection: "column",
          gap: "var(--space-4)",
        }}
        role="log"
        aria-live="polite"
        aria-busy={loading}
        aria-label={isNe ? "परामर्श कुराकानी" : "Consultation conversation"}
      >
        {(!birth || !includeChart) && (
          <div
            style={{
              padding: "var(--space-3)",
              borderRadius: "var(--radius-sm)",
              border: "1px solid var(--border-gold)",
              background: "var(--bg-subtle)",
              fontSize: "var(--type-small)",
              color: "var(--text-mid)",
            }}
          >
            {!birth
              ? (isNe
                  ? "व्यक्तिगत कुण्डली, दशा र गोचर फलादेशका लागि माथि जन्म विवरण भर्नुहोस्।"
                  : "Enter your birth details above to get personalized chart, dasha, and transit readings.")
              : (isNe
                  ? "कुण्डली सन्दर्भ हाल बन्द छ। उत्तर आफ्नो जन्म कुण्डलीमा आधारित बनाउन माथि 'कुण्डली सन्दर्भ: सक्रिय' छान्नुहोस्।"
                  : "Chart Context is currently off. Enable 'Chart Context: Active' above to ground answers in your natal chart.")}
          </div>
        )}
        {messages.map((m, idx) => {
          const isUser = m.role === "user";
          return (
            <div
              key={idx}
              style={{
                display: "flex",
                gap: "var(--space-3)",
                alignSelf: isUser ? "flex-end" : "flex-start",
                maxWidth: isUser ? "85%" : "92%",
              }}
            >
              {!isUser && (
                <div
                  style={{
                    width: "32px",
                    height: "32px",
                    borderRadius: "50%",
                    background: "linear-gradient(135deg, var(--gold-vivid) 0%, var(--cyan-vivid) 100%)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    flexShrink: 0,
                    boxShadow: "0 2px 10px rgba(0,0,0,0.4)",
                  }}
                  aria-hidden="true"
                >
                  <Bot size={17} color="var(--bg-base)" />
                </div>
              )}

              <div
                style={{
                  background: isUser ? "var(--gold-dim)" : "var(--bg-subtle)",
                  border: isUser ? "1px solid var(--gold-border)" : "1px solid var(--border-subtle)",
                  borderRadius: "var(--radius-md)",
                  padding: "var(--space-4)",
                  color: "var(--text-high)",
                  fontSize: "var(--type-body)",
                  lineHeight: 1.6,
                  width: "100%",
                }}
              >
                {isUser ? (
                  <div style={{ whiteSpace: "pre-wrap" }}>{m.text}</div>
                ) : (
                  <div className="markdown-chat-body">
                    {m.text && !(m.isStreaming && isOpenUIResponse(m.text)) ? (
                      <OpenUIMessageRenderer
                        text={m.text}
                        isStreaming={Boolean(m.isStreaming)}
                        onFollowUp={handleFollowUp}
                      />
                    ) : (
                      <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-2)" }}>
                        {m.isStreaming || !m.text ? (
                          <>
                            <div style={{ display: "flex", alignItems: "center", gap: "8px", color: "var(--text-mid)", fontSize: "var(--type-body)" }}>
                              <span
                                style={{
                                  width: "8px",
                                  height: "8px",
                                  borderRadius: "50%",
                                  backgroundColor: "var(--gold-vivid)",
                                  flexShrink: 0,
                                  animation: "shimmer 1.5s infinite linear",
                                }}
                                aria-hidden="true"
                              />
                              <span role="status">{THINKING_STAGES[Math.floor(thinkingSeconds / 4) % THINKING_STAGES.length]}</span>
                              <span aria-hidden="true" style={{ color: "var(--text-low)", fontSize: "var(--type-micro)" }}>{thinkingSeconds}s</span>
                            </div>
                            {m.isStreaming && thinkingSeconds >= 12 && (
                              <div className="consult-wait-hint" role="note">
                                {isNe
                                  ? "साझा निःशुल्क AI व्यस्त हुँदा उत्तर २ देखि ३ मिनेटसम्म लाग्न सक्छ। कृपया यो पृष्ठ खुला राख्नुहोस्।"
                                  : "The shared free AI can take 2 to 3 minutes when busy. Please keep this page open."}
                              </div>
                            )}
                            <div className="skeleton" style={{ height: "14px", width: "70%" }} />
                            <div className="skeleton" style={{ height: "14px", width: "90%" }} />
                            <div className="skeleton" style={{ height: "14px", width: "40%" }} />
                          </>
                        ) : (
                          <span role="status" style={{ color: "var(--text-low)", fontSize: "var(--type-body)" }}>Thinking...</span>
                        )}
                      </div>
                    )}
                    {m.isStreaming && m.text && !isOpenUIResponse(m.text) && (
                      <span
                        style={{
                          display: "inline-block",
                          width: "6px",
                          height: "14px",
                          marginLeft: "4px",
                          backgroundColor: "var(--gold-bright)",
                          verticalAlign: "middle",
                          boxShadow: "0 0 8px rgba(229,185,76,0.8)",
                          animation: "shimmer 1.5s infinite linear",
                        }}
                        aria-hidden="true"
                      />
                    )}
                  </div>
                )}

                {/* Explicit AI-unavailable / template-answer state. */}
                {!isUser && !m.isStreaming && (m.notice || m.model === "fallback") && (
                  <ServiceNoticeBanner
                    noticeCode={m.notice?.code}
                    isPartial={
                      m.notice?.code === "service_unavailable" &&
                      Boolean(m.text.trim()) &&
                      !m.text.trim().startsWith("**")
                    }
                    isNe={isNe}
                    canRetry={idx === messages.length - 1 && !loading}
                    onRetry={handleRegenerate}
                  />
                )}

                {/* Compact Citation Source List */}
                {!isUser && !m.isStreaming && m.citations && m.citations.length > 0 && (
                  <div
                    style={{
                      marginTop: "var(--space-2)",
                      display: "flex",
                      flexWrap: "wrap",
                      gap: "6px",
                    }}
                    role="group"
                    aria-label={isNe ? "उद्धृत शास्त्रीय स्रोतहरू" : "Cited scriptural sources"}
                  >
                    {(() => {
                      const refNumbers = citationReferenceNumbers(m);
                      return m.citations.map((c, idx) => {
                        const refNo = refNumbers[idx] ?? idx + 1;
                        const loc = citationLocation(c, isNe);
                        return (
                          <button
                            key={idx}
                            type="button"
                            onClick={() => setInspectingMessage(m)}
                            className="badge badge-gold"
                            style={{ fontSize: "var(--type-micro)", cursor: "pointer" }}
                            aria-label={isNe ? `स्रोत हेर्नुहोस्: ${c.work}` : `Show source ${refNo}: ${c.work}`}
                          >
                            [{refNo}] {c.work}{loc ? `, ${loc}` : ""}
                          </button>
                        );
                      });
                    })()}
                  </div>
                )}

                {/* Assistant footer with Explainable "Why" Button (not on the greeting) */}
                {!isUser && m.text && !m.isStreaming && !(idx === 0 && isGreetingMessage(m.text)) && (
                  <div
                    style={{
                      marginTop: "var(--space-3)",
                      paddingTop: "var(--space-2)",
                      borderTop: "1px solid var(--border-subtle)",
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      flexWrap: "wrap",
                      gap: "var(--space-2)",
                    }}
                  >
                    <div style={{ fontSize: "var(--type-micro)", color: "var(--text-low)", fontFamily: "var(--font-mono)" }} title={m.model || undefined}>
                      {m.model && m.model !== "fallback" ? (
                        <>
                          {isNe ? "मोडेल" : "Model"}: {friendlyModelName(m.model) || m.model} | {isNe ? "स्वीस एफिमरिस आधारित" : "Swiss Ephemeris grounded"}
                        </>
                      ) : (
                        <>{isNe ? "शास्त्रीय नमुना उत्तर (AI उपलब्ध छैन)" : "Classical template answer (AI unavailable)"}</>
                      )}
                      {m.thoughtSeconds != null && (isNe ? ` | ${m.thoughtSeconds} सेकेन्डमा तयार` : ` | Thought for ${m.thoughtSeconds}s`)}
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: "4px", flexWrap: "wrap" }}>
                      <button
                        type="button"
                        onClick={() => {
                          if (navigator.clipboard) {
                            const readable = isOpenUIResponse(m.text) ? extractOpenUIText(m.text) : m.text;
                            navigator.clipboard.writeText(readable).catch(() => {});
                          }
                          setCopiedIdx(idx);
                          setTimeout(() => setCopiedIdx((cur) => (cur === idx ? null : cur)), 1500);
                        }}
                        className="chip"
                        style={{ cursor: "pointer", display: "inline-flex", alignItems: "center", gap: "4px", fontSize: "var(--type-micro)", padding: "3px 8px" }}
                        aria-label={
                          copiedIdx === idx
                            ? isNe ? "उत्तर कपी भयो" : "Answer copied"
                            : isNe ? "उत्तर कपी गर्नुहोस्" : "Copy answer"
                        }
                      >
                        {copiedIdx === idx ? <Check size={12} color="var(--emerald)" aria-hidden="true" /> : <Copy size={12} aria-hidden="true" />}
                        <span>{copiedIdx === idx ? (isNe ? "कपी भयो" : "Copied") : (isNe ? "कपी" : "Copy")}</span>
                      </button>
                      {copiedIdx === idx && (
                        <span role="status" className="sr-only">
                          {isNe ? "उत्तर कपी भयो" : "Answer copied"}
                        </span>
                      )}
                      {idx === messages.length - 1 && (
                        <button
                          type="button"
                          onClick={handleRegenerate}
                          className="chip"
                          style={{ cursor: "pointer", display: "inline-flex", alignItems: "center", gap: "4px", fontSize: "var(--type-micro)", padding: "3px 8px" }}
                          aria-label={isNe ? "उत्तर पुनः तयार गर्नुहोस्" : "Regenerate answer"}
                        >
                          <RotateCcw size={12} aria-hidden="true" />
                          <span>{isNe ? "पुनः तयार" : "Regenerate"}</span>
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleFeedback(m, idx, "up")}
                        className="chip consult-feedback-btn"
                        style={{ cursor: "pointer", display: "inline-flex", alignItems: "center", justifyContent: "center", padding: "8px", color: m.feedback === "up" ? "var(--emerald)" : undefined }}
                        aria-label={isNe ? "राम्रो उत्तर" : "Good answer"}
                        aria-pressed={m.feedback === "up"}
                      >
                        <ThumbsUp size={12} aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleFeedback(m, idx, "down")}
                        className="chip consult-feedback-btn"
                        style={{ cursor: "pointer", display: "inline-flex", alignItems: "center", justifyContent: "center", padding: "8px", color: m.feedback === "down" ? "var(--rose)" : undefined }}
                        aria-label={isNe ? "कमजोर उत्तर" : "Bad answer"}
                        aria-pressed={m.feedback === "down"}
                      >
                        <ThumbsDown size={12} aria-hidden="true" />
                      </button>
                      {feedbackSavedIdx === idx && (
                        <span role="status" style={{ fontSize: "var(--type-micro)", color: "var(--emerald)" }}>
                          {isNe ? "धन्यवाद, सुरक्षित भयो" : "Thanks, feedback saved"}
                        </span>
                      )}
                      <button
                        type="button"
                        onClick={() => setInspectingMessage(m)}
                        className="chip active"
                        style={{
                          cursor: "pointer",
                          display: "inline-flex",
                          alignItems: "center",
                          gap: "var(--space-1)",
                          fontSize: "var(--type-micro)",
                          padding: "3px 9px",
                        }}
                        aria-label={isNe ? "शास्त्रीय आधार र जाँच हेर्नुहोस्" : "Inspect scriptural basis and validation"}
                      >
                        <HelpCircle size={12} color="var(--gold-vivid)" aria-hidden="true" />
                        <span>{isNe ? "किन? यो उत्तरको आधार हेर्नुहोस्" : "Why? Inspect this answer"}</span>
                      </button>
                    </div>
                  </div>
                )}

                {/* Inline Retry Consultation button on error */}
                {!isUser && !m.isStreaming && (m.text.includes("**Consultation") || m.text.includes("**Backend Unreachable**")) && (
                  <div style={{ marginTop: "var(--space-3)", paddingTop: "var(--space-2)", borderTop: "1px solid var(--border-subtle)" }}>
                    <button
                      type="button"
                      onClick={handleRegenerate}
                      className="chip active"
                      style={{
                        cursor: "pointer",
                        display: "inline-flex",
                        alignItems: "center",
                        gap: "var(--space-1)",
                        fontSize: "var(--type-micro)",
                        padding: "4px 10px",
                        color: "var(--gold-bright)",
                      }}
                    >
                      <RotateCcw size={12} color="var(--gold-vivid)" aria-hidden="true" />
                      <span>{lang === "ne" ? "पुनः प्रयास गर्नुहोस्" : "Retry consultation"}</span>
                    </button>
                  </div>
                )}

              </div>

              {isUser && (
                <div
                  style={{
                    width: "32px",
                    height: "32px",
                    borderRadius: "50%",
                    background: "var(--gold-dim)",
                    border: "1px solid var(--gold-border)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    flexShrink: 0,
                  }}
                  aria-hidden="true"
                >
                  <User size={16} color="var(--gold-bright)" />
                </div>
              )}
            </div>
          );
        })}

        {error && (
          <div className="card" style={{ padding: "var(--space-3)", color: "var(--rose)", borderColor: "var(--rose)" }} role="alert">
            {isNe ? "त्रुटि: " : "Error: "}{error}
          </div>
        )}

        {/* Anchor for auto-scroll */}
        <div ref={threadEndRef} />

        {/* Floating Scroll to Bottom pill when user scrolled up */}
        {showScrollBottom && (
          <button
            type="button"
            onClick={() => {
              userScrolledUpRef.current = false;
              setShowScrollBottom(false);
              scrollToBottom(true);
            }}
            className="chip"
            style={{
              position: "sticky",
              bottom: "var(--space-2)",
              alignSelf: "center",
              display: "flex",
              alignItems: "center",
              gap: "6px",
              padding: "6px 14px",
              borderRadius: "9999px",
              background: "var(--bg-elevated)",
              border: "1px solid var(--gold-border)",
              color: "var(--gold-vivid)",
              boxShadow: "0 4px 14px rgba(0,0,0,0.35)",
              fontSize: "var(--type-micro)",
              fontWeight: 600,
              zIndex: 10,
              cursor: "pointer",
            }}
            aria-label={isNe ? "कुराकानीको तल जानुहोस्" : "Scroll to bottom"}
          >
            <ArrowDown size={13} aria-hidden="true" />
            <span>{lang === "ne" ? "तल जानुहोस्" : "Scroll to bottom"}</span>
          </button>
        )}
      </div>

      {/* Input Form (own state so typing never rerenders the thread) */}
      <ConsultComposer
        loading={loading}
        isNe={isNe}
        placeholder={t.consultation.inputPlaceholder}
        sendLabel={t.consultation.sendBtn}
        stopLabel={t.consultation.stopBtn}
        resetKey={composerResetKey}
        onSend={handleComposerSend}
        onStop={handleStop}
      />
        </div>

        {/* Citations panel for the latest assistant answer */}
        {latestAssistant && (
          <aside
            className="consult-sources-col"
            aria-label={isNe ? "यो उत्तरका शास्त्रीय स्रोतहरू" : "Scriptural sources for this answer"}
          >
            <section className="card consult-sources">
              <button
                type="button"
                className="consult-sources-toggle"
                aria-expanded={sourcePanelOpen}
                aria-controls="consult-sources-body"
                onClick={() => setSourcePanelOpen((v) => !v)}
              >
                <span className="consult-sources-toggle-label">
                  <BookOpen size={14} color="var(--gold-vivid)" aria-hidden="true" />
                  <span>{isNe ? "यो उत्तरका स्रोतहरू" : "Sources for this answer"}</span>
                  {latestCitations.length > 0 && (
                    <span className="badge badge-gold">
                      {isNe
                        ? String(latestCitations.length).replace(/\d/g, (d) => "०१२३४५६७८९"[Number(d)])
                        : latestCitations.length}
                    </span>
                  )}
                </span>
                <ChevronDown
                  size={15}
                  className={`consult-sources-chevron${sourcePanelOpen ? " is-open" : ""}`}
                  aria-hidden="true"
                />
              </button>
              {sourcePanelOpen && (
                <div id="consult-sources-body" className="consult-sources-body">
                  {latestCitations.length === 0 ? (
                    <p className="consult-sources-empty">
                      {isNe
                        ? "यो उत्तरमा शास्त्रीय उद्धरण छैन।"
                        : "No scriptural citations in this answer."}
                    </p>
                  ) : (
                    <ol className="consult-sources-list">
                      {latestCitations.map((c, i) => {
                        const refNo = latestReferenceNumbers[i] ?? i + 1;
                        const loc = citationLocation(c, isNe);
                        return (
                          <li key={`${c.work}-${c.chapter}-${c.verse}-${i}`}>
                            <div className="consult-source-ref">
                              <strong>[{refNo}] {c.work}</strong>
                              <span>{loc || (isNe ? "शास्त्रीय सन्दर्भ" : "Classical reference")}</span>
                            </div>
                            {c.text && <p className="consult-source-text">{c.text}</p>}
                          </li>
                        );
                      })}
                    </ol>
                  )}
                  {hasChartCorrection(latestAssistant.validation) && (
                    <p className="consult-sources-warn">
                      {isNe
                        ? "कुण्डलीसँग नमिल्ने केही कथन जाँचमा सुधारिएको छ।"
                        : "Some statements were checked against your chart and corrected."}
                    </p>
                  )}
                  {latestCitations.length > 0 && (
                    <button
                      type="button"
                      className="native-btn consult-sources-open"
                      onClick={() => setInspectingMessage(latestAssistant)}
                    >
                      <HelpCircle size={12} aria-hidden="true" />
                      {isNe ? "पूरा जाँच हेर्नुहोस्" : "Open full inspection"}
                    </button>
                  )}
                </div>
              )}
            </section>
          </aside>
        )}
      </div>

      {inspectingMessage && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            backgroundColor: "var(--bg-overlay)",
            backdropFilter: "blur(8px)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 300,
            padding: "var(--space-4)",
          }}
          onClick={() => setInspectingMessage(null)}
        >
          <div
            ref={inspectorDialogRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="inspector-modal-title"
            tabIndex={-1}
            className="card"
            style={{
              width: "100%",
              maxWidth: "740px",
              maxHeight: "85vh",
              overflowY: "auto",
              padding: "var(--space-6)",
              border: "1px solid var(--gold-border)",
              background: "var(--bg-elevated, var(--bg-card))",
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "var(--space-4)", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "var(--space-3)" }}>
              <div>
                <h3 id="inspector-modal-title" style={{ fontSize: "var(--type-heading)", fontWeight: 700, display: "flex", alignItems: "center", gap: "var(--space-2)", color: "var(--text-high)" }}>
                  <Compass size={18} color="var(--gold-vivid)" aria-hidden="true" />
                  {isNe ? "उत्तरको जाँच" : "Answer Inspection"}
                </h3>
                <p style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", marginTop: "2px", fontFamily: "var(--font-mono)" }}>
                  {inspectingMessage.model && inspectingMessage.model !== "fallback"
                    ? `${isNe ? "मोडेल" : "Model"}: ${friendlyModelName(inspectingMessage.model) || inspectingMessage.model}`
                    : isNe ? "शास्त्रीय नमुना उत्तर" : "Classical template answer"}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setInspectingMessage(null)}
                style={{ background: "transparent", border: "none", color: "var(--text-mid)", cursor: "pointer", padding: "0", width: "44px", height: "44px", display: "inline-flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}
                aria-label={isNe ? "जाँच प्यानल बन्द गर्नुहोस्" : "Close inspection panel"}
              >
                <X size={18} aria-hidden="true" />
              </button>
            </div>

            {hasChartCorrection(inspectingMessage.validation) && (
              <div style={{ marginBottom: "var(--space-4)", padding: "var(--space-3)", borderRadius: "var(--radius-sm)", background: "var(--bg-subtle)", border: "1px solid var(--border-subtle)" }}>
                <div style={{ fontWeight: 600, fontSize: "var(--type-label)", color: "var(--amber)", marginBottom: "4px" }}>
                  {isNe ? "उत्तर जाँच: कुण्डली अनुरूप सुधार गरियो" : "Answer check: chart corrections applied"}
                </div>
                <div style={{ fontSize: "var(--type-micro)", color: "var(--text-low)" }}>
                  {isNe
                    ? "कुण्डलीसँग नमिल्ने कथनहरू सच्याइएका वा हटाइएका छन्।"
                    : "Statements that did not match your birth chart were corrected or removed."}
                </div>
              </div>
            )}

            <div style={{ fontWeight: 600, fontSize: "var(--type-label)", color: "var(--text-high)", marginBottom: "var(--space-2)" }}>
              {isNe ? "प्राप्त शास्त्रीय श्लोकहरू" : "Retrieved Verses"} ({inspectingMessage.citations?.length || inspectingMessage.references?.length || 0})
            </div>
            {(inspectingMessage.citations && inspectingMessage.citations.length > 0) ? (
              <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-3)" }}>
                {inspectingMessage.citations.map((c, i) => {
                  const loc = citationLocation(c, isNe);
                  return (
                  <div key={i} style={{ background: "var(--bg-subtle)", border: "1px solid var(--gold-border)", borderRadius: "var(--radius-sm)", padding: "var(--space-3) var(--space-4)" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "var(--space-1)", flexWrap: "wrap", gap: "var(--space-2)" }}>
                      <span style={{ fontWeight: 600, color: "var(--gold-vivid)", fontSize: "var(--type-body)" }}>
                        [{inspectingRefNumbers[i] ?? i + 1}] {c.work}
                      </span>
                      <span className="badge badge-cyan">
                        {loc || (isNe ? "सन्दर्भ" : "Reference")}
                      </span>
                    </div>
                    <div style={{ fontSize: "var(--type-label)", color: "var(--text-high)", fontStyle: "italic", lineHeight: 1.6 }}>
                      {c.text}
                    </div>
                  </div>
                  );
                })}
              </div>
            ) : (inspectingMessage.references && inspectingMessage.references.length > 0) ? (
              <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-3)" }}>
                {inspectingMessage.references.map((r, i) => {
                  const loc = citationLocation(r, isNe);
                  return (
                  <div key={i} style={{ background: "var(--bg-subtle)", border: "1px solid var(--border-subtle)", borderRadius: "var(--radius-sm)", padding: "var(--space-3) var(--space-4)" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "var(--space-1)", flexWrap: "wrap", gap: "var(--space-2)" }}>
                      <span style={{ fontWeight: 600, color: "var(--gold-vivid)", fontSize: "var(--type-body)" }}>
                        [{i + 1}] {r.work}
                      </span>
                      <span className="badge badge-cyan">
                        {loc || (isNe ? "सन्दर्भ" : "Reference")}
                      </span>
                    </div>
                    <div style={{ fontSize: "var(--type-label)", color: "var(--text-high)", fontStyle: "italic", lineHeight: 1.6 }}>
                      {r.text}
                    </div>
                  </div>
                  );
                })}
              </div>
            ) : (
              <div style={{ color: "var(--text-mid)", fontSize: "var(--type-body)" }}>
                {isNe ? "यो उत्तरका लागि प्राप्त श्लोक छैनन्।" : "No retrieved verses for this response."}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
