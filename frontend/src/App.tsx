import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { CommandEditor } from "./components/CommandEditor";
import { FloatingDock } from "./components/FloatingDock";
import { HeroCard } from "./components/HeroCard";
import { ConcaveCorner } from "./components/NotchFillets";
import { PixaMascot } from "./components/PixaMascot";
import { SettingsView } from "./components/SettingsView";
import type {
  ContextSnapshotResponse,
  HistoryItem,
  ModelInfo,
  PromptStyleType,
  SessionInfo,
  SettingsModel,
} from "./types";

declare global {
  interface Window {
    pywebview?: {
      api?: {
        set_always_on_top?: (value: boolean) => void;
        set_pinned?: (value: boolean) => void;
        set_busy?: (value: boolean) => void;
        set_expanded?: (value: boolean) => void;
        set_monitor?: (index: number) => void;
        set_dock_position?: (side: string, yPercent: number) => void;
        quit_app?: () => void;
      };
    };
    SpeechRecognition?: any;
    webkitSpeechRecognition?: any;
  }
}

const DEFAULT_SETTINGS: SettingsModel = {
  stt_engine: "whisper",
  whisper_model: "large-v3-turbo",
  language: "id",
  mic_device_id: "",
  auto_refine: true,
  prompt_style: "singkat",
  hotkey: "ctrl+shift+space",
  always_on_top: true,
  default_model: "",
  use_vocab_hints: true,
  theme: "light",
  mascot_color: "#FF4FA3",
  mascot_eye_style: "kapsul",
  mascot_type: "api",
  ui_style: "default",
  dock_side: "right",
  dock_y_percent: 50,
  auto_startup: false,
  monitor_index: 0,
};

export default function App() {
  const [view, setView] = useState<"main" | "settings">("main");
  const [expanded, setExpanded] = useState(true);

  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [selectedSessionId, setSelectedSessionId] = useState("");
  const [selectedModelId, setSelectedModelId] = useState("");
  const [settings, setSettings] = useState<SettingsModel>(DEFAULT_SETTINGS);

  const [snapshot, setSnapshot] = useState<ContextSnapshotResponse | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);

  const [loadingSessions, setLoadingSessions] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [refining, setRefining] = useState(false);
  const [editorFocused, setEditorFocused] = useState(false);

  const [durationSeconds, setDurationSeconds] = useState(0);
  const [levels, setLevels] = useState<number[]>(Array(24).fill(0));
  const [commandText, setCommandText] = useState("");
  const [rawBackup, setRawBackup] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [happyFlash, setHappyFlash] = useState(false);
  const [isSleeping, setIsSleeping] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const recordingRef = useRef(false);
  const transcribingRef = useRef(false);
  const recordSeqRef = useRef(0);
  const lastTypingAtRef = useRef(0);
  const saveTimerRef = useRef<number | null>(null);
  const pendingUpdatesRef = useRef<Partial<SettingsModel>>({});
  const recognitionRef = useRef<any>(null);
  const finalTranscriptRef = useRef("");
  const latestTranscriptRef = useRef("");
  const audioStreamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const waveTimerRef = useRef<number | null>(null);
  const recordStartRef = useRef<number>(0);

  recordingRef.current = recording;
  transcribingRef.current = transcribing;

  // Apply theme & ui-style attributes to document root
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", settings.theme);
    document.documentElement.setAttribute("data-ui-style", settings.ui_style || "default");
  }, [settings.theme, settings.ui_style]);

  // Auto-sleep mascot after 25s of inactivity when idle
  useEffect(() => {
    let idleTimer: number;
    const resetIdle = () => {
      setIsSleeping(false);
      window.clearTimeout(idleTimer);
      idleTimer = window.setTimeout(() => {
        if (!recordingRef.current && !transcribingRef.current) {
          setIsSleeping(true);
        }
      }, 25000);
    };
    resetIdle();
    window.addEventListener("pointerdown", resetIdle, { passive: true });
    window.addEventListener("keydown", resetIdle, { passive: true });
    window.addEventListener("mousemove", resetIdle, { passive: true });
    return () => {
      window.clearTimeout(idleTimer);
      window.removeEventListener("pointerdown", resetIdle);
      window.removeEventListener("keydown", resetIdle);
      window.removeEventListener("mousemove", resetIdle);
    };
  }, []);

  // Inform desktop side-notch controller when busy so proximity hover won't collapse mid-work or in Settings
  useEffect(() => {
    const recentlyTyped = Date.now() - lastTypingAtRef.current < 1500;
    const busy =
      recording ||
      transcribing ||
      refining ||
      view === "settings" ||
      (editorFocused && recentlyTyped);
    window.pywebview?.api?.set_busy?.(busy);
  }, [recording, transcribing, refining, editorFocused, view]);

  // Allow Esc key to return from Settings to Main view
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && view === "settings") {
        setView("main");
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [view]);

  // Clear editor focus when window loses focus so notch collapses cleanly when moving mouse away
  useEffect(() => {
    const onBlur = () => setEditorFocused(false);
    window.addEventListener("blur", onBlur);
    return () => window.removeEventListener("blur", onBlur);
  }, []);

  // Listen for side-notch expand/collapse events from pywebview shell
  useEffect(() => {
    const onNotchState = (event: Event) => {
      const detail = (event as CustomEvent<{ expanded?: boolean }>).detail;
      if (typeof detail?.expanded === "boolean") {
        setExpanded(detail.expanded);
        if (!detail.expanded) {
          setView("main");
        }
      }
    };
    window.addEventListener("pixa:notch-state", onNotchState);
    return () => window.removeEventListener("pixa:notch-state", onNotchState);
  }, []);

  const refreshSessions = useCallback(async (autoSelectFirst = false) => {
    setLoadingSessions(true);
    try {
      const list = await api.listSessions(40);
      setSessions(list);
      if (autoSelectFirst && list.length > 0) {
        setSelectedSessionId((prev) => prev || list[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memuat daftar sesi.");
    } finally {
      setLoadingSessions(false);
    }
  }, []);

  const loadHistory = useCallback(async () => {
    try {
      const items = await api.listHistory(30);
      setHistory(items);
    } catch {
      // non-fatal
    }
  }, []);

  useEffect(() => {
    const boot = async () => {
      try {
        const [loadedSettings, loadedModels] = await Promise.all([
          api.getSettings(),
          api.listModels(false),
        ]);
        setSettings(loadedSettings);
        setModels(loadedModels);

        const defaultModel =
          loadedSettings.default_model ||
          loadedModels.find((m) => m.id === "gemini-4-hydrogen-low")?.id ||
          loadedModels[0]?.id ||
          "gemini-4-hydrogen-low";
        setSelectedModelId(defaultModel);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Backend Pixa belum terhubung.");
      }
      await refreshSessions(true);
      await loadHistory();
    };
    void boot();
  }, [refreshSessions, loadHistory]);

  useEffect(() => {
    if (!selectedSessionId) {
      setSnapshot(null);
      void api.setActiveSession("").catch(() => {});
      return;
    }
    void api.setActiveSession(selectedSessionId).catch(() => {});
    api
      .getSessionContext(selectedSessionId)
      .then((snap) => setSnapshot(snap))
      .catch(() => setSnapshot(null));
  }, [selectedSessionId]);

  useEffect(() => {
    if (!recording || settings.stt_engine === "web_speech") return;
    const id = window.setInterval(async () => {
      try {
        const st = await api.audioLevel();
        setDurationSeconds(st.duration_seconds);
        setLevels(st.levels);
      } catch {
        // ignore transient polling errors
      }
    }, 80);

    return () => {
      window.clearInterval(id);
    };
  }, [recording, settings.stt_engine]);

  const handleRefine = useCallback(
    async (overrideText?: string) => {
      const text = (overrideText ?? commandText).trim();
      if (!text) return;
      setError(null);
      setRawBackup(text);
      setRefining(true);
      try {
        const res = await api.refinePrompt({
          model_id: selectedModelId || "gemini-4-hydrogen-low",
          session_id: selectedSessionId,
          raw_transcript: text,
          style: settings.prompt_style,
          auto_sync: true,
        });
        setCommandText(res.refined_prompt);
        setHappyFlash(true);
        window.setTimeout(() => setHappyFlash(false), 1100);
        if (selectedSessionId) {
          const snap = await api.getSessionContext(selectedSessionId);
          setSnapshot(snap);
        }
        await refreshSessions(false);
        await loadHistory();
      } catch (err) {
        setError(err instanceof Error ? err.message : "Gagal merapikan prompt.");
      } finally {
        setRefining(false);
      }
    },
    [commandText, selectedModelId, selectedSessionId, settings.prompt_style, refreshSessions, loadHistory]
  );

  const cleanupWebSpeechAudio = useCallback(() => {
    if (waveTimerRef.current !== null) {
      window.clearInterval(waveTimerRef.current);
      waveTimerRef.current = null;
    }
    if (audioStreamRef.current) {
      audioStreamRef.current.getTracks().forEach((t) => t.stop());
      audioStreamRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
  }, []);

  const handleToggleRecord = useCallback(async () => {
    if (transcribingRef.current) return;
    setError(null);
    setView("main");

    if (settings.stt_engine === "web_speech") {
      if (!recordingRef.current) {
        const SpeechRecognitionCtor =
          window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRecognitionCtor) {
          setError("Web Speech API tidak tersedia di WebView ini. Pakai faster-whisper di Settings.");
          return;
        }

        finalTranscriptRef.current = "";
        latestTranscriptRef.current = "";
        setRawBackup(null);
        setDurationSeconds(0);
        setLevels(Array(24).fill(0));
        recordStartRef.current = Date.now();

        const rec = new SpeechRecognitionCtor();
        rec.continuous = true;
        rec.interimResults = true;
        rec.lang = settings.language === "en" ? "en-US" : "id-ID";

        rec.onresult = (event: any) => {
          let finalText = "";
          let interimText = "";
          for (let i = 0; i < event.results.length; i++) {
            const chunk = event.results[i][0].transcript;
            if (event.results[i].isFinal) {
              finalText += chunk + " ";
            } else {
              interimText += chunk;
            }
          }
          const combined = (finalText + interimText).trim();
          finalTranscriptRef.current = finalText.trim();
          latestTranscriptRef.current = combined;
          setCommandText(combined);
        };

        rec.onerror = (event: any) => {
          const code = event?.error || "unknown";
          if (code === "no-speech") return;
          setError(`Web Speech error: ${code}`);
        };

        rec.onend = () => {
          cleanupWebSpeechAudio();
          setRecording(false);
          setDurationSeconds(0);
          setLevels(Array(24).fill(0));
        };

        recognitionRef.current = rec;
        try {
          rec.start();
          setRecording(true);
        } catch (err) {
          setError(err instanceof Error ? err.message : "Gagal memulai Web Speech.");
          return;
        }

        try {
          const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
          audioStreamRef.current = stream;
          const ctx = new AudioContext();
          audioCtxRef.current = ctx;
          const source = ctx.createMediaStreamSource(stream);
          const analyser = ctx.createAnalyser();
          analyser.fftSize = 64;
          source.connect(analyser);
          const data = new Uint8Array(analyser.frequencyBinCount);
          const barBuf = Array(24).fill(0);

          waveTimerRef.current = window.setInterval(() => {
            setDurationSeconds((Date.now() - recordStartRef.current) / 1000);
            analyser.getByteTimeDomainData(data);
            let sum = 0;
            for (let i = 0; i < data.length; i++) {
              const v = (data[i] - 128) / 128;
              sum += v * v;
            }
            const rms = Math.min(1, Math.sqrt(sum / data.length) * 6.0);
            barBuf.shift();
            barBuf.push(rms);
            setLevels([...barBuf]);
          }, 80);
        } catch {
          waveTimerRef.current = window.setInterval(() => {
            setDurationSeconds((Date.now() - recordStartRef.current) / 1000);
          }, 250);
        }
        return;
      }

      const rec = recognitionRef.current;
      recognitionRef.current = null;
      if (rec) {
        try {
          rec.stop();
        } catch {
          // ignore
        }
      }
      cleanupWebSpeechAudio();
      setRecording(false);
      setDurationSeconds(0);
      setLevels(Array(24).fill(0));
      const finalText = (latestTranscriptRef.current || finalTranscriptRef.current).trim();
      if (settings.auto_refine && finalText) {
        await handleRefine(finalText);
      }
      return;
    }

    if (!recordingRef.current) {
      try {
        await api.audioStart();
        recordSeqRef.current += 1;
        setRawBackup(null);
        setDurationSeconds(0);
        setLevels(Array(24).fill(0));
        setRecording(true);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Gagal memulai rekaman.");
      }
      return;
    }

    const seq = recordSeqRef.current;
    setRecording(false);
    setTranscribing(true);
    try {
      const res = await api.audioStop(selectedSessionId, settings.whisper_model);
      if (seq === recordSeqRef.current) {
        setCommandText(res.text);
        if (settings.auto_refine && res.text.trim()) {
          await handleRefine(res.text);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memproses audio.");
    } finally {
      setTranscribing(false);
      setDurationSeconds(0);
      setLevels(Array(24).fill(0));
    }
  }, [
    selectedSessionId,
    settings.stt_engine,
    settings.language,
    settings.whisper_model,
    settings.auto_refine,
    handleRefine,
    cleanupWebSpeechAudio,
  ]);

  useEffect(() => {
    const handler = () => {
      void handleToggleRecord();
    };
    window.addEventListener("pixa:toggle-record", handler);
    return () => window.removeEventListener("pixa:toggle-record", handler);
  }, [handleToggleRecord]);

  const handleCopy = async () => {
    if (!commandText.trim()) return;
    try {
      await navigator.clipboard.writeText(commandText);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = commandText;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
    }
    setCopied(true);
    setHappyFlash(true);
    window.setTimeout(() => setCopied(false), 1600);
    window.setTimeout(() => setHappyFlash(false), 1000);
  };

  const handleSyncContext = async (forceFull: boolean) => {
    if (!selectedSessionId) return;
    setError(null);
    setSyncing(true);
    try {
      const snap = await api.syncSession(
        selectedSessionId,
        selectedModelId || "gemini-4-hydrogen-low",
        forceFull
      );
      setSnapshot(snap);
      if (snap.error) setError(snap.error);
      await refreshSessions(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menyinkronkan konteks.");
    } finally {
      setSyncing(false);
    }
  };

  const handleUpdateSettings = async (updates: Partial<SettingsModel>) => {
    setSettings((prev) => ({ ...prev, ...updates }));
    if (updates.always_on_top !== undefined) {
      window.pywebview?.api?.set_pinned?.(updates.always_on_top);
      window.pywebview?.api?.set_always_on_top?.(updates.always_on_top);
    }
    // Debounce frequent saves (color picker drag / vertical slider drag) so backend isn't spammed
    pendingUpdatesRef.current = { ...pendingUpdatesRef.current, ...updates };
    if (saveTimerRef.current !== null) {
      window.clearTimeout(saveTimerRef.current);
    }
    saveTimerRef.current = window.setTimeout(async () => {
      const payload = pendingUpdatesRef.current;
      pendingUpdatesRef.current = {};
      saveTimerRef.current = null;
      try {
        await api.updateSettings(payload);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Gagal menyimpan pengaturan.");
      }
    }, 180);
  };

  const handleSelectModel = (id: string) => {
    setSelectedModelId(id);
    void handleUpdateSettings({ default_model: id });
  };

  const handleSelectStyle = (style: PromptStyleType) => {
    void handleUpdateSettings({ prompt_style: style });
  };

  const activeSession = sessions.find((s) => s.id === selectedSessionId);
  const activeModel = models.find((m) => m.id === selectedModelId);
  const contextTitle = activeSession?.title || "Tanpa Konteks";
  const modelName = activeModel?.name || selectedModelId || "Gemini Hydrogen";

  const latestRms = levels.length > 0 ? levels[levels.length - 1] : 0;
  const mascotState: "idle" | "listening" | "thinking" | "happy" | "sleeping" = recording
    ? "listening"
    : refining || transcribing
      ? "thinking"
      : happyFlash
        ? "happy"
        : isSleeping
          ? "sleeping"
          : "idle";

  const isLeft = settings.dock_side === "left";
  const glassRimStroke =
    settings.ui_style === "liquid_glass"
      ? settings.theme === "dark"
        ? "rgba(255, 255, 255, 0.30)"
        : "rgba(255, 255, 255, 0.72)"
      : undefined;

  // Unified DOM notch morph for buttery-smooth Nusa-style expand/collapse
  return (
    <main className={`notch-viewport ${isLeft ? "side-left" : "side-right"}`}>
      <div className="notch-shell">
        <div
          className={`notch-morph ${expanded ? "is-expanded" : "is-collapsed"}`}
          onClick={
            !expanded
              ? () => {
                  setExpanded(true);
                  window.pywebview?.api?.set_expanded?.(true);
                }
              : undefined
          }
        >
          <div className="notch-fillet-row notch-fillet-top">
            <ConcaveCorner
              size={expanded ? 24 : 20}
              position={isLeft ? "top-left" : "top-right"}
              rimStroke={glassRimStroke}
            />
          </div>

          <div className="notch-body">
            {!expanded ? (
              <div className="notch-collapsed-content">
                {recording && <span className="tab-record-dot" />}
                <PixaMascot
                  mascotType={settings.mascot_type}
                  color={settings.mascot_color}
                  eyeStyle={settings.mascot_eye_style}
                  theme={settings.theme}
                  size={48}
                  state={mascotState}
                  rmsLevel={latestRms}
                  interactive={false}
                />
              </div>
            ) : (
              <div className="notch-expanded-content">
                {view === "settings" ? (
                  <SettingsView
                    settings={settings}
                    sessions={sessions}
                    selectedSessionId={selectedSessionId}
                    onSelectSession={setSelectedSessionId}
                    onRefreshSessions={() => void refreshSessions(false)}
                    loadingSessions={loadingSessions}
                    models={models}
                    selectedModelId={selectedModelId}
                    onSelectModel={handleSelectModel}
                    snapshot={snapshot}
                    syncing={syncing}
                    onSyncContext={(forceFull) => void handleSyncContext(forceFull)}
                    history={history}
                    onLoadHistoryItem={(item) => {
                      setCommandText(item.refined_prompt);
                      setRawBackup(item.raw_transcript || null);
                      setView("main");
                    }}
                    onDeleteHistoryItem={(id) => {
                      void api.deleteHistory(id).then(() => loadHistory());
                    }}
                    onUpdateSettings={(u) => void handleUpdateSettings(u)}
                    onBack={() => setView("main")}
                  />
                ) : (
                  <>
                    <HeroCard
                      contextTitle={contextTitle}
                      modelName={modelName}
                      style={settings.prompt_style}
                      onSelectStyle={handleSelectStyle}
                      onOpenSettings={() => setView("settings")}
                      mascotType={settings.mascot_type}
                      mascotColor={settings.mascot_color}
                      mascotEyeStyle={settings.mascot_eye_style}
                      theme={settings.theme}
                      mascotState={mascotState}
                      rmsLevel={latestRms}
                    />

                    <CommandEditor
                      value={commandText}
                      onChange={(val) => {
                        lastTypingAtRef.current = Date.now();
                        setCommandText(val);
                      }}
                      shimmering={refining || transcribing}
                      error={error}
                      onDismissError={() => setError(null)}
                      canRestoreRaw={Boolean(rawBackup && rawBackup !== commandText && !refining)}
                      onRestoreRaw={() => {
                        if (rawBackup !== null) {
                          setCommandText(rawBackup);
                          setRawBackup(null);
                        }
                      }}
                      onFocusChange={setEditorFocused}
                    />

                    <FloatingDock
                      recording={recording}
                      transcribing={transcribing}
                      refining={refining}
                      durationSeconds={durationSeconds}
                      levels={levels}
                      copied={copied}
                      hasText={Boolean(commandText.trim())}
                      onRefine={() => void handleRefine()}
                      onToggleRecord={() => void handleToggleRecord()}
                      onCopy={() => void handleCopy()}
                    />
                  </>
                )}
              </div>
            )}
          </div>

          <div className="notch-fillet-row notch-fillet-bottom">
            <ConcaveCorner
              size={expanded ? 24 : 20}
              position={isLeft ? "bottom-left" : "bottom-right"}
              rimStroke={glassRimStroke}
            />
          </div>
        </div>
      </div>
    </main>
  );
}
