
import { useState, useRef, useEffect, useCallback } from "react";

import {
  Send,
  Stethoscope,
  Bot,
  User,
  LoaderCircle,
  AlertCircle,
  Mic,
  MicOff,
  Volume2,
  Plus,
  Trash2,
  RefreshCw,
  PanelLeftClose,
  PanelLeftOpen,
  Menu,
  MoreHorizontal,
  X,
} from "lucide-react";

import api from "../services/api";
import { useAuth } from "../context/AuthContext";

const getConversationTitle = (conversation, titleOverrides) =>
  conversation.title?.trim() || titleOverrides[conversation.id] || "নতুন কথোপকথন";

const getConversationDateGroup = (timestamp) => {
  const date = new Date(timestamp);
  const today = new Date();
  const startOfToday = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
  const startOfDate = Date.UTC(date.getFullYear(), date.getMonth(), date.getDate());
  const daysAgo = Math.round((startOfToday - startOfDate) / 86400000);

  if (daysAgo <= 0) return "আজ";
  if (daysAgo === 1) return "গতকাল";
  if (daysAgo <= 7) return "গত ৭ দিন";
  return "আগের";
};

const DATE_GROUPS = ["আজ", "গতকাল", "গত ৭ দিন", "আগের"];

const FACILITY_SECTION_MARKER =
  "\u09b8\u09cd\u09ac\u09be\u09b8\u09cd\u09a5\u09cd\u09af\u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0\u09c7\u09b0 \u09a1\u09be\u099f\u09be\u09ac\u09c7\u09b8\u09ad\u09bf\u09a4\u09cd\u09a4\u09bf\u0995 \u09a4\u09a5\u09cd\u09af:";

const getUniqueFacilities = (facilities) => {
  const unique = new Map();
  (Array.isArray(facilities) ? facilities : []).forEach((facility) => {
    const key = facility.id ?? (facility.name + "-" + (facility.address || facility.area_name || ""));
    const previous = unique.get(key);
    if (!previous) {
      unique.set(key, facility);
      return;
    }

    const services = new Map();
    [...(previous.matched_services || []), ...(facility.matched_services || [])]
      .forEach((service) => {
        services.set(
          service.service_name + "-" + service.service_category,
          service,
        );
      });
    unique.set(key, { ...previous, matched_services: [...services.values()] });
  });
  return [...unique.values()];
};

const SERVICE_LABELS_BN = {
  emergency: "\u099c\u09b0\u09c1\u09b0\u09bf \u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be",
  opd: "\u09a1\u09be\u0995\u09cd\u09a4\u09be\u09b0 \u09a6\u09c7\u0996\u09be\u09a8\u09cb",
  pharmacy: "\u0993\u09b7\u09c1\u09a7 \u09aa\u09be\u0993\u09df\u09be",
  pathology: "\u09b0\u0995\u09cd\u09a4 \u0993 \u0985\u09a8\u09cd\u09af\u09be\u09a8\u09cd\u09af \u09aa\u09b0\u09c0\u0995\u09cd\u09b7\u09be",
  ambulance: "\u0985\u09cd\u09af\u09be\u09ae\u09cd\u09ac\u09c1\u09b2\u09c7\u09a8\u09cd\u09b8",
  "operation theater": "\u0985\u09aa\u09be\u09b0\u09c7\u09b6\u09a8",
  ipd: "\u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2\u09c7 \u09ad\u09b0\u09cd\u09a4\u09bf",
  cardiology: "\u09b9\u09c3\u09a6\u09b0\u09cb\u0997\u09c7\u09b0 \u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be",
  "ent & head neck surgery": "\u0995\u09be\u09a8, \u09a8\u09be\u0995 \u0993 \u0997\u09b2\u09be\u09b0 \u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be",
  ophthalmology: "\u099a\u09cb\u0996\u09c7\u09b0 \u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be",
  "gynecology & obstetrics": "\u09a8\u09be\u09b0\u09c0 \u0993 \u09aa\u09cd\u09b0\u09b8\u09c2\u09a4\u09bf \u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be",
  oncology: "\u0995\u09cd\u09af\u09be\u09a8\u09cd\u09b8\u09be\u09b0\u09c7\u09b0 \u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be",
  "diabetes & endocrinology": "ডায়াবেটিস ও হরমোন বিভাগ",
  endocrinology: "হরমোন ও ডায়াবেটিস বিভাগ",
  pediatrics: "শিশু বিভাগ",
  orthopedics: "হাড় ও অর্থোপেডিক বিভাগ",
  dermatology: "চর্মরোগ বিভাগ",
  gastroenterology: "পরিপাকতন্ত্র ও লিভার বিভাগ",
  pulmonology: "বক্ষব্যাধি ও শ্বাসতন্ত্র বিভাগ",
  neurology: "স্নায়ুরোগ বিভাগ",
  dental: "দন্ত বিভাগ",
  "general medicine": "সাধারণ চিকিৎসা",
};

const getServiceLabel = (serviceName) => {
  const name = typeof serviceName === "string" ? serviceName.trim() : "";
  const banglaLabel = SERVICE_LABELS_BN[name.toLocaleLowerCase()];
  return banglaLabel ? `${banglaLabel} (${name})` : name;
};

const cleanLocationPart = (value) => {
  if (typeof value !== "string") return "";

  return value
    .split(/[,;|]/)
    .map((part) => part
      .replace(/\b(?:urban\s+)?ward\s*(?:no\.?|number|#)?\s*[-:]?\s*\d+[a-z]?\b/gi, "")
      .replace(/(?:\u0993\u09af\u09bc\u09be\u09b0\u09cd\u09a1|\u0993\u09df\u09be\u09b0\u09cd\u09a1)\s*(?:\u09a8\u0982|\u09a8\u09ae\u09cd\u09ac\u09b0|#)?\s*[-:]?\s*[\u09e6-\u09ef0-9]+/gi, "")
      .replace(/\s+/g, " ")
      .trim())
    .filter(Boolean)
    .join(", ");
};

const getFacilityLocation = (facility) => {
  const parts = [facility.address, facility.area_name, facility.upazila, facility.district]
    .map(cleanLocationPart)
    .filter(Boolean);
  const uniqueParts = [...new Map(parts.map((part) => [part.toLocaleLowerCase(), part])).values()];
  return uniqueParts.slice(0, 3).join(", ");
};

function FacilityResultCard({ facility }) {
  const name = facility.name_bangla?.trim() || facility.name?.trim();
  const location = getFacilityLocation(facility);
  const phone = typeof facility.contact_number === "string"
    ? facility.contact_number.trim()
    : "";
  const services = [...new Set(
    (Array.isArray(facility.matched_services) ? facility.matched_services : [])
      .map((service) => getServiceLabel(service.service_name))
      .filter(Boolean),
  )];

  return (
    <article className="min-w-0 rounded-xl border border-teal-200 bg-white p-3 sm:p-4">
      {name && <h3 className="break-words text-sm font-bold leading-6 text-slate-900">{name}</h3>}

      {location && (
        <p className="mt-2 break-words text-sm leading-6 text-slate-600">
          <span className="font-medium text-slate-700">{"\u09a0\u09bf\u0995\u09be\u09a8\u09be:"}</span> {location}
        </p>
      )}

      {services.length > 0 && (
        <div className="mt-2">
          <span className="text-sm font-medium text-slate-700">{"\u09b8\u09c7\u09ac\u09be:"}</span>
          <ul className="ml-1 inline-flex flex-wrap gap-x-2 text-sm leading-6 text-slate-700">
            {services.map((service) => <li key={service}>{service}</li>)}
          </ul>
        </div>
      )}

      {phone && (
        <p className="mt-2 break-all text-sm text-slate-700">
          <span className="font-medium">{"\u09ab\u09cb\u09a8:"}</span>{" "}
          <a href={"tel:" + phone} className="text-teal-800 underline underline-offset-2">
            {phone}
          </a>
        </p>
      )}
    </article>
  );
}

function HealthcareAssistant() {
  const { user } = useAuth();

  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const sendInFlightRef = useRef(false);
  const [error, setError] = useState("");
  const [conversationId, setConversationId] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [openingConversation, setOpeningConversation] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [openMenuId, setOpenMenuId] = useState(null);
  const [titleOverrides, setTitleOverrides] = useState({});

  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [speakingId, setSpeakingId] = useState(null);

  const messagesEndRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);
  const audioRef = useRef(null);
  const audioUrlRef = useRef(null);


  // =====================================
  // Automatically Scroll to Latest Message
  // =====================================

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
    });
  }, [messages, loading, transcribing]);


  // =====================================
  // Cleanup Microphone and Audio Resources
  // =====================================

  useEffect(() => {
    return () => {
      if (
        mediaRecorderRef.current &&
        mediaRecorderRef.current.state !== "inactive"
      ) {
        mediaRecorderRef.current.stop();
      }

      if (audioRef.current) {
        audioRef.current.pause();
      }

      if (audioUrlRef.current) {
        URL.revokeObjectURL(audioUrlRef.current);
      }
    };
  }, []);


  // =====================================
  // Display API Errors
  // =====================================

  const handleApiError = (err) => {
    console.error("Healthcare Assistant Error:", err);

    const status = err.response?.status;

    if (status === 401) {
      setError(
        "আপনার লগইন সেশন শেষ হয়েছে। অনুগ্রহ করে আবার Login করুন।"
      );
    } else if (status === 422) {
      setError("আপনার প্রশ্ন বা অডিও সঠিকভাবে পাঠানো হয়নি।");
    } else if (status === 502) {
      setError(
        "AI Assistant এই মুহূর্তে উত্তর দিতে পারছে না। কিছুক্ষণ পর আবার চেষ্টা করুন।"
      );
    } else if (status === 404) {
      setError("এই কথোপকথনটি পাওয়া যায়নি। তালিকা হালনাগাদ করে আবার চেষ্টা করুন।");
    } else if (status === 503) {
      setError("কথোপকথনের ইতিহাস এখন পাওয়া যাচ্ছে না। কিছুক্ষণ পর আবার চেষ্টা করুন।");
    } else {
      setError(
        "সার্ভারের সঙ্গে যোগাযোগ করা যাচ্ছে না। অনুগ্রহ করে আবার চেষ্টা করুন।"
      );
    }
  };


  const fetchConversations = useCallback(async () => {
    setHistoryLoading(true);
    try {
      const { data } = await api.get("/api/assistant/conversations", {
        params: { offset: 0, limit: 100 },
      });
      setConversations(data.conversations || []);
    } catch (err) {
      handleApiError(err);
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    const timeout = window.setTimeout(fetchConversations, 0);
    return () => window.clearTimeout(timeout);
  }, [fetchConversations, user?.id]);

  // =====================================
  // Reusable Chat Function
  // Text and Voice Questions
  // =====================================

  const sendQuestion = async (userQuestion) => {
    const trimmedQuestion = userQuestion.trim();

    if (!trimmedQuestion || loading || openingConversation || sendInFlightRef.current) return;
    sendInFlightRef.current = true;

    setError("");
    setQuestion("");

    const userMessageId = `pending-${Date.now()}`;

    setMessages((prev) => [
      ...prev,
      {
        id: userMessageId,
        text: trimmedQuestion,
        sender: "user",
      },
    ]);

    setLoading(true);

    try {
      const response = await api.post(
        "/api/assistant/chat",
        {
          question: trimmedQuestion,
          conversation_id: conversationId,
        }
      );

      const assistantMessageId = `pending-${Date.now()}-assistant`;
      setConversationId(response.data.conversation_id);

      setMessages((prev) => [
        ...prev,
        {
          id: assistantMessageId,
          text: response.data.answer,
          displayText: Array.isArray(response.data.facilities) && response.data.facilities.length > 0
            ? (response.data.answer.split(FACILITY_SECTION_MARKER)[0].trim() || response.data.answer.replace(FACILITY_SECTION_MARKER, "").trim())
            : response.data.answer.replace(FACILITY_SECTION_MARKER, "").trim(),
          facilities: getUniqueFacilities(response.data.facilities),
          sender: "assistant",
        },
      ]);
      await fetchConversations();
    } catch (err) {
      setMessages((prev) => prev.filter((message) => message.id !== userMessageId));
      handleApiError(err);
    } finally {
      sendInFlightRef.current = false;
      setLoading(false);
    }
  };

  const startNewConversation = () => {
    if (loading || transcribing || recording || openingConversation) return;
    setConversationId(null);
    setMessages([]);
    setQuestion("");
    setError("");
    setOpenMenuId(null);
    setMobileSidebarOpen(false);
  };

  const openConversation = async (id) => {
    if (id === conversationId) {
      setMobileSidebarOpen(false);
      return;
    }
    if (loading || transcribing || recording || openingConversation) return;
    setOpeningConversation(true);
    setError("");
    try {
      const { data } = await api.get(`/api/assistant/conversations/${id}`);
      setMessages((data.messages || []).map((message) => {
        const content = message.role === "assistant"
          ? message.content.replace(FACILITY_SECTION_MARKER, "").trim()
          : message.content;
        return {
          id: message.id,
          text: content,
          sender: message.role,
        };
      }));
      setConversationId(data.id);
      if (!data.title?.trim()) {
        const firstQuestion = data.messages?.find((message) => message.role === "user")?.content;
        if (firstQuestion) {
          setTitleOverrides((current) => ({
            ...current,
            [data.id]: firstQuestion.trim().slice(0, 52),
          }));
        }
      }
      setQuestion("");
      setOpenMenuId(null);
      setMobileSidebarOpen(false);
    } catch (err) {
      handleApiError(err);
    } finally {
      setOpeningConversation(false);
    }
  };

  const deleteConversation = async (id) => {
    if (loading || transcribing || recording || openingConversation) return;
    if (!window.confirm("এই কথোপকথনটি মুছে ফেলতে চান? এটি আর ফিরিয়ে আনা যাবে না।")) return;
    setError("");
    try {
      await api.delete(`/api/assistant/conversations/${id}`);
      setConversations((current) => current.filter((item) => item.id !== id));
      if (id === conversationId) {
        setConversationId(null);
        setMessages([]);
        setQuestion("");
      }
      setOpenMenuId(null);
      await fetchConversations();
    } catch (err) {
      handleApiError(err);
    }
  };


  // =====================================
  // Handle Normal Text Chat
  // =====================================

  const handleSend = async (e) => {
    e.preventDefault();

    if (loading || recording || transcribing) return;

    await sendQuestion(question);
  };


  // =====================================
  // Start Voice Recording
  // =====================================

  const startRecording = async () => {
    if (loading || transcribing || recording) return;

    setError("");

    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error(
          "আপনার browser microphone recording support করে না।"
        );
      }

      const stream =
        await navigator.mediaDevices.getUserMedia({
          audio: true,
        });

      const supportedTypes = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/mp4",
      ];

      const mimeType = supportedTypes.find((type) =>
        MediaRecorder.isTypeSupported(type)
      );

      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);

      audioChunksRef.current = [];

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      recorder.onstop = async () => {
        const audioBlob = new Blob(
          audioChunksRef.current,
          {
            type: recorder.mimeType || "audio/webm",
          }
        );

        stream.getTracks().forEach((track) => {
          track.stop();
        });

        mediaRecorderRef.current = null;
        setRecording(false);

        if (!audioBlob.size) {
          setError("কোনো অডিও রেকর্ড করা যায়নি। আবার চেষ্টা করুন।");
          return;
        }

        await transcribeAudio(audioBlob);
      };

      mediaRecorderRef.current = recorder;

      recorder.start();

      setRecording(true);
    } catch (err) {
      console.error("Microphone Error:", err);

      setRecording(false);

      if (err.name === "NotAllowedError") {
        setError(
          "Microphone permission দেওয়া হয়নি। Browser settings থেকে microphone permission দিন।"
        );
      } else if (err.name === "NotFoundError") {
        setError("কোনো microphone পাওয়া যায়নি।");
      } else {
        setError(
          err.message || "Microphone চালু করা যায়নি।"
        );
      }
    }
  };


  // =====================================
  // Stop Recording
  // =====================================

  const stopRecording = () => {
    const recorder = mediaRecorderRef.current;

    if (recorder && recorder.state !== "inactive") {
      recorder.stop();
    }
  };


  // =====================================
  // Send Recorded Audio to Gemini STT
  // =====================================

  const transcribeAudio = async (audioBlob) => {
    setError("");
    setTranscribing(true);

    try {
      const extension = audioBlob.type.includes("mp4")
        ? "mp4"
        : "webm";

      const formData = new FormData();

      formData.append(
        "audio",
        audioBlob,
        `recording.${extension}`
      );

      const response = await api.post(
        "/api/assistant/transcribe",
        formData
      );

      const transcript = response.data.transcript?.trim();

      if (!transcript) {
        throw new Error("কথা থেকে কোনো text পাওয়া যায়নি।");
      }

      setQuestion(transcript);

      setTranscribing(false);

      // Send transcript to existing chat API
      await sendQuestion(transcript);

    } catch (err) {
      console.error("STT Error:", err);

      if (err.response) {
        handleApiError(err);
      } else {
        setError(
          err.message || "Voice থেকে text তৈরি করা যায়নি। আবার চেষ্টা করুন।"
        );
      }

      setTranscribing(false);
    }
  };


  // =====================================
  // Play AI Response Using Gemini TTS
  // =====================================

  const playSpeech = async (text, messageId) => {
    // Stop currently playing audio
    if (
      speakingId === messageId &&
      audioRef.current
    ) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      setSpeakingId(null);
      return;
    }

    setError("");

    try {
      // Stop previous audio
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current = null;
      }

      if (audioUrlRef.current) {
        URL.revokeObjectURL(audioUrlRef.current);
        audioUrlRef.current = null;
      }

      setSpeakingId(messageId);

      const response = await api.post(
        "/api/assistant/speech",
        {
          text: text,
        },
        {
          responseType: "blob",
        }
      );

      const audioBlob = response.data;

      if (!audioBlob || audioBlob.size === 0) {
        throw new Error("Audio তৈরি করা যায়নি।");
      }

      const audioUrl = URL.createObjectURL(audioBlob);

      audioUrlRef.current = audioUrl;

      const audio = new Audio(audioUrl);

      audioRef.current = audio;

      audio.onended = () => {
        setSpeakingId(null);

        URL.revokeObjectURL(audioUrl);

        audioUrlRef.current = null;
        audioRef.current = null;
      };

      audio.onerror = () => {
        setSpeakingId(null);
        setError("Audio play করা যাচ্ছে না।");
      };

      await audio.play();

    } catch (err) {
      console.error("TTS Error:", err);

      setSpeakingId(null);

      if (err.response) {
        handleApiError(err);
      } else {
        setError(
          err.message || "Voice response তৈরি করা যায়নি।"
        );
      }

      if (audioUrlRef.current) {
        URL.revokeObjectURL(audioUrlRef.current);
        audioUrlRef.current = null;
      }

      audioRef.current = null;
    }
  };


  // =====================================
  // UI
  // =====================================

  const groupedConversations = DATE_GROUPS.map((group) => ({
    group,
    items: conversations.filter((conversation) =>
      getConversationDateGroup(conversation.updated_at || conversation.created_at) === group
    ),
  })).filter(({ items }) => items.length > 0);
  const activeConversation = conversations.find((item) => item.id === conversationId);
  const historyActionsDisabled = loading || transcribing || recording || openingConversation;

  return (
    <div className="flex h-dvh min-h-[480px] overflow-hidden bg-white text-slate-800">
      {mobileSidebarOpen && (
        <button
          type="button"
          aria-label="ইতিহাস বন্ধ করুন"
          onClick={() => setMobileSidebarOpen(false)}
          className="fixed inset-0 z-40 bg-slate-950/40 md:hidden"
        />
      )}

      <aside className={`fixed inset-y-0 left-0 z-50 flex w-[min(86vw,320px)] flex-col border-r border-slate-200 bg-slate-50 transition-transform duration-200 md:static md:z-auto md:translate-x-0 ${sidebarCollapsed ? "md:w-[76px]" : "md:w-[280px]"} ${mobileSidebarOpen ? "translate-x-0" : "-translate-x-full"}`}>
        <div className={`flex h-16 shrink-0 items-center border-b border-slate-200 px-4 ${sidebarCollapsed ? "md:justify-center md:px-2" : "justify-between"}`}>
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-teal-700 text-white">
              <Stethoscope size={20} />
            </div>
            <div className={sidebarCollapsed ? "md:hidden" : ""}>
              <p className="font-bold leading-tight text-slate-900">CareGuide</p>
              <p className="text-xs text-slate-500">স্বাস্থ্য সহকারী</p>
            </div>
          </div>
          <button type="button" onClick={() => setMobileSidebarOpen(false)} className="rounded-lg p-2 text-slate-500 hover:bg-slate-200 md:hidden" aria-label="বন্ধ করুন"><X size={19} /></button>
        </div>

        <div className={`shrink-0 p-3 ${sidebarCollapsed ? "md:px-2" : ""}`}>
          <button type="button" onClick={startNewConversation} disabled={historyActionsDisabled} title="নতুন চ্যাট" className={`flex min-h-11 w-full items-center gap-3 rounded-xl border border-slate-200 bg-white px-3 text-sm font-semibold text-slate-800 shadow-sm hover:bg-teal-50 disabled:opacity-50 ${sidebarCollapsed ? "md:justify-center md:px-0" : ""}`}>
            <Plus size={19} className="shrink-0 text-teal-700" />
            <span className={sidebarCollapsed ? "md:hidden" : ""}>নতুন চ্যাট</span>
          </button>
          <button type="button" onClick={fetchConversations} disabled={historyLoading} title="ইতিহাস হালনাগাদ" className={`mt-2 flex min-h-10 w-full items-center gap-3 rounded-xl px-3 text-sm text-slate-600 hover:bg-slate-200 disabled:opacity-50 ${sidebarCollapsed ? "md:justify-center md:px-0" : ""}`}>
            <RefreshCw size={17} className={`shrink-0 ${historyLoading ? "animate-spin" : ""}`} />
            <span className={sidebarCollapsed ? "md:hidden" : ""}>ইতিহাস হালনাগাদ</span>
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
          {!sidebarCollapsed && <p className="px-3 pb-2 pt-1 text-xs font-semibold uppercase tracking-wide text-slate-400">কথোপকথনের ইতিহাস</p>}
          {historyLoading ? (
            <div className="flex items-center gap-2 px-3 py-4 text-sm text-slate-500"><LoaderCircle size={16} className="animate-spin" /><span className={sidebarCollapsed ? "md:hidden" : ""}>লোড হচ্ছে...</span></div>
          ) : conversations.length === 0 ? (
            <p className={`px-3 py-3 text-sm text-slate-500 ${sidebarCollapsed ? "md:hidden" : ""}`}>এখনও কোনো কথোপকথন নেই।</p>
          ) : (
            groupedConversations.map(({ group, items }) => (
              <section key={group} className="mb-3">
                {!sidebarCollapsed && <h2 className="px-3 py-2 text-xs font-semibold text-slate-400">{group}</h2>}
                <ul className="space-y-1">
                  {items.map((conversation) => {
                    const title = getConversationTitle(conversation, titleOverrides);
                    const isActive = conversation.id === conversationId;
                    return (
                      <li key={conversation.id} className={`group relative flex items-center rounded-xl ${isActive ? "bg-teal-100 text-teal-950" : "text-slate-700 hover:bg-slate-200/80"}`}>
                        <button type="button" onClick={() => openConversation(conversation.id)} disabled={historyActionsDisabled || isActive} title={title} className={`flex min-h-10 min-w-0 flex-1 items-center gap-3 rounded-xl px-3 py-2 text-left text-sm disabled:cursor-default ${sidebarCollapsed ? "md:justify-center md:px-0" : ""}`}>
                          <Stethoscope size={17} className="shrink-0 opacity-70" />
                          <span className={`min-w-0 flex-1 truncate ${sidebarCollapsed ? "md:hidden" : ""}`}>{title}</span>
                        </button>
                        <button type="button" onClick={() => setOpenMenuId(openMenuId === conversation.id ? null : conversation.id)} disabled={historyActionsDisabled} aria-label={`${title} বিকল্প`} title="বিকল্প" className={`mr-1 rounded-lg p-2 text-slate-500 hover:bg-white disabled:opacity-40 ${sidebarCollapsed ? "md:absolute md:right-0 md:top-0 md:translate-x-1/2 md:bg-white md:shadow" : ""}`}>
                          <MoreHorizontal size={18} />
                        </button>
                        {openMenuId === conversation.id && (
                          <div className="absolute right-1 top-11 z-20 min-w-36 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg">
                            <button type="button" onClick={() => deleteConversation(conversation.id)} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm font-medium text-red-700 hover:bg-red-50"><Trash2 size={16} /> মুছে ফেলুন</button>
                          </div>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </section>
            ))
          )}
        </div>

        <div className={`shrink-0 border-t border-slate-200 p-3 ${sidebarCollapsed ? "md:px-2" : ""}`}>
          <div className={`truncate px-2 text-xs text-slate-500 ${sidebarCollapsed ? "md:hidden" : ""}`}>{user?.full_name || "CareGuide ব্যবহারকারী"}</div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 shrink-0 items-center gap-3 border-b border-slate-200 px-3 sm:px-5">
          <button type="button" onClick={() => setMobileSidebarOpen(true)} className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 md:hidden" aria-label="কথোপকথনের ইতিহাস খুলুন"><Menu size={21} /></button>
          <button type="button" onClick={() => setSidebarCollapsed((current) => !current)} className="hidden rounded-lg p-2 text-slate-600 hover:bg-slate-100 md:inline-flex" aria-label={sidebarCollapsed ? "সাইডবার প্রসারিত করুন" : "সাইডবার ছোট করুন"} title={sidebarCollapsed ? "ইতিহাস দেখান" : "ইতিহাস ছোট করুন"}>
            {sidebarCollapsed ? <PanelLeftOpen size={20} /> : <PanelLeftClose size={20} />}
          </button>
          <div className="min-w-0 flex-1">
            <h1 className="truncate text-sm font-semibold text-slate-900 sm:text-base">{activeConversation ? getConversationTitle(activeConversation, titleOverrides) : "CareGuide Healthcare Assistant"}</h1>
            <p className="truncate text-xs text-slate-500">আপনার স্বাস্থ্যবিষয়ক প্রশ্ন করুন</p>
          </div>
          <div className="hidden items-center gap-2 rounded-full bg-teal-50 px-3 py-1.5 text-xs font-medium text-teal-800 sm:flex"><Stethoscope size={15} /> CareGuide</div>
        </header>

        <main className="flex min-h-0 flex-1 flex-col">
          <div className="min-h-0 flex-1 overflow-y-auto px-4 py-6 sm:px-8">
            <div className="mx-auto flex min-h-full w-full max-w-3xl flex-col justify-end gap-6">
              {messages.length === 0 && (
                <div className="my-auto flex flex-col items-center justify-center py-12 text-center">
                  <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-teal-100 text-teal-800"><Bot size={30} /></div>
                  <h2 className="mt-5 text-xl font-bold text-slate-900">স্বাগতম CareGuide-এ!</h2>
                  <p className="mt-2 max-w-md text-sm leading-7 text-slate-600">স্বাস্থ্যবিষয়ক সাধারণ প্রশ্ন লিখুন অথবা মাইক্রোফোনে বাংলায় বলুন।</p>
                </div>
              )}
              {messages.map((message) => (
                <div key={message.id} className={"flex items-start gap-3 " + (message.sender === "user" ? "justify-end" : "justify-start")}>
                  {message.sender === "assistant" && <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-teal-100 text-teal-800"><Bot size={19} /></div>}
                  <div className={"min-w-0 " + (message.facilities?.length ? "max-w-[96%] sm:max-w-[92%]" : "max-w-[88%] sm:max-w-[82%]") + " " + (message.sender === "user" ? "order-first" : "")}>
                    {(message.displayText || message.text) && (
                      <div className={"rounded-2xl px-4 py-3.5 text-[15px] leading-7 whitespace-pre-wrap " + (message.sender === "user" ? "rounded-tr-md bg-teal-700 text-white" : "rounded-tl-md bg-slate-100 text-slate-800")}>
                        {message.displayText || message.text}
                      </div>
                    )}
                    {message.facilities?.length > 0 && (
                      <div className={`mt-2 grid min-w-0 gap-3 ${message.facilities.length > 1 ? "sm:grid-cols-2" : ""}`}>
                        {message.facilities.map((facility) => (
                          <FacilityResultCard key={facility.id ?? facility.name} facility={facility} />
                        ))}
                      </div>
                    )}
                    {message.sender === "assistant" && (
                      <button type="button" onClick={() => playSpeech(message.text, message.id)} disabled={speakingId !== null && speakingId !== message.id} className="mt-2 inline-flex items-center gap-2 rounded-lg px-2 py-1 text-sm text-teal-700 hover:bg-teal-50 disabled:opacity-50" aria-label="উত্তর শুনুন">
                        {speakingId === message.id ? <><LoaderCircle size={16} className="animate-spin" /> অডিও চলছে / বন্ধ করুন</> : <><Volume2 size={16} /> শুনুন</>}
                      </button>
                    )}
                  </div>
                  {message.sender === "user" && <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-200 text-slate-600"><User size={18} /></div>}
                </div>
              ))}
              {transcribing && <div className="flex items-center gap-2 text-sm text-teal-700"><LoaderCircle size={18} className="animate-spin" />আপনার কথা থেকে লেখা তৈরি হচ্ছে...</div>}
              {loading && <div className="flex items-center gap-3 text-sm text-slate-500"><div className="flex h-8 w-8 items-center justify-center rounded-full bg-teal-100 text-teal-800"><Bot size={19} /></div><LoaderCircle size={17} className="animate-spin" />CareGuide উত্তর তৈরি করছে...</div>}
              {error && <div role="alert" className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700"><AlertCircle size={19} className="mt-0.5 shrink-0" /><p>{error}</p></div>}
              <div ref={messagesEndRef} />
            </div>
          </div>

          <div className="shrink-0 border-t border-slate-200 bg-white px-3 pb-[max(12px,env(safe-area-inset-bottom))] pt-3 sm:px-6 sm:pt-4">
            <div className="mx-auto max-w-3xl">
              {recording && <div className="mb-2 flex items-center justify-center gap-2 text-sm text-red-600"><span className="h-2 w-2 animate-pulse rounded-full bg-red-600" />রেকর্ড হচ্ছে... কথা শেষ হলে Stop চাপুন।</div>}
              <form onSubmit={handleSend} className="flex items-end gap-2 rounded-2xl border border-slate-300 bg-white p-2 shadow-sm focus-within:border-teal-500 focus-within:ring-2 focus-within:ring-teal-100 sm:gap-3 sm:p-2.5">
                <input type="text" value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="আপনার স্বাস্থ্যবিষয়ক প্রশ্ন লিখুন..." disabled={loading || recording || transcribing || openingConversation} className="min-w-0 flex-1 border-0 bg-transparent px-2 py-2 text-[15px] outline-none placeholder:text-slate-400 disabled:bg-slate-50" />
                <button type="button" onClick={recording ? stopRecording : startRecording} disabled={loading || transcribing || openingConversation} className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-white transition disabled:bg-slate-300 ${recording ? "bg-red-600 hover:bg-red-700" : "bg-teal-700 hover:bg-teal-800"}`} aria-label={recording ? "রেকর্ড বন্ধ করুন" : "কথা রেকর্ড করুন"}>{recording ? <MicOff size={20} /> : <Mic size={20} />}</button>
                <button type="submit" disabled={!question.trim() || loading || recording || transcribing || openingConversation} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-teal-700 text-white transition hover:bg-teal-800 disabled:bg-slate-300" aria-label="বার্তা পাঠান"><Send size={20} /></button>
              </form>
              <p className="mt-2 text-center text-xs text-slate-400">CareGuide সাধারণ স্বাস্থ্যতথ্য দেয়; জরুরি প্রয়োজনে চিকিৎসকের পরামর্শ নিন।</p>
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}

export default HealthcareAssistant;
