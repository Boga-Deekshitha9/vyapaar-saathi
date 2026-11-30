'use client';

import React, { useEffect, useRef, useState, useCallback } from 'react';
import {
  Mic,
  Square,
  Send,
  Volume2,
  VolumeX,
  RotateCcw,
  Sparkles,
  Languages,
  Info,
  Trash2,
  Loader2,
  CheckCircle2,
  XCircle,
} from 'lucide-react';
import { useBusinessStore } from '@/hooks/useBusinessStore';
import { getActiveBusiness } from '@/services/auth';
import {
  sendVoiceChat,
  transcribeVoiceAudio,
  confirmVoiceAction,
  VoiceAssistantResponse,
  VoiceTranscriptionResponse,
} from '@/services/apiClient';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { LANGUAGE_OPTIONS, UI_TRANSLATIONS } from '@/lib/i18n';
import { SUGGESTED_VOICE_COMMANDS } from '@/data/mockData';
import { LanguageCode } from '@/types';

type RecordingState =
  | 'idle'
  | 'listening'
  | 'uploading'
  | 'transcribing'
  | 'processing';

interface ConvMessage {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  localizedSubtitle?: string;
  timestamp: string;
  language: LanguageCode;
  confirmationPending?: boolean;
  confirmationId?: string | null;
  conversationId?: string;
  pendingActionSummary?: Record<string, unknown> | null;
  actionExecuted?: boolean;
  actionStatus?: 'pending' | 'confirmed' | 'cancelled';
}

function nowTime(): string {
  return new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });
}

function speak(text: string, lang: string) {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = lang;
  window.speechSynthesis.speak(utterance);
}

export default function VoiceAssistantPage() {
  const {
    language,
    setLanguage,
    pushToast,
    refreshInventoryAndSales,
  } = useBusinessStore();
  const t = UI_TRANSLATIONS[language];

  const [recordingState, setRecordingState] = useState<RecordingState>('idle');
  const [recordingDurationMs, setRecordingDurationMs] = useState(0);
  const [uploadDurationMs, setUploadDurationMs] = useState<number | null>(null);
  const [transcription, setTranscription] =
    useState<VoiceTranscriptionResponse | null>(null);
  const [transcriptDraft, setTranscriptDraft] = useState('');
  const [voiceTimings, setVoiceTimings] = useState<Record<string, number>>({});
  const [micPermission, setMicPermission] = useState<'unknown' | 'granted' | 'denied'>('unknown');
  const [liveTranscript, setLiveTranscript] = useState('');
  const [manualInput, setManualInput] = useState('');
  const [ttsEnabled, setTtsEnabled] = useState(true);
  const [messages, setMessages] = useState<ConvMessage[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isConfirming, setIsConfirming] = useState(false);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const streamRef = useRef<MediaStream | null>(null);
  const recordingStartedAtRef = useRef<number | null>(null);
  const lastRecordingDurationRef = useRef(0);
  const recordingTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const isSubmittingRef = useRef(false);
  const isStartingRecordingRef = useRef(false);
  const retryAudioRef = useRef<Blob | null>(null);
  const voiceIdempotencyKeyRef = useRef<string | null>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  const activeBusiness = getActiveBusiness();
  const businessId = activeBusiness?.id;

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach((t) => t.stop());
      if (recordingTimerRef.current) clearInterval(recordingTimerRef.current);
    };
  }, []);

  // ── Add greeting on mount ───────────────────────────────────────
  useEffect(() => {
    const greeting =
      language === 'te'
        ? 'నమస్కారం! నేను వ్యాపార్ సాథి. ఈరోజు మీ వ్యాపారంలో నేను ఎలా సహాయపడగలను?'
        : language === 'hi'
        ? 'नमस्ते! मैं व्यापार साथी हूँ। आज मैं आपके व्यापार में कैसे मदद कर सकता हूँ?'
        : 'Hello! I am Vyapaar Saathi. How can I help with your business today?';

    setMessages([
      {
        id: 'greeting',
        role: 'assistant',
        text: greeting,
        timestamp: nowTime(),
        language,
      },
    ]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ── Handle backend response ─────────────────────────────────────
  const handleVoiceResponse = useCallback(
    (resp: VoiceAssistantResponse, userText: string) => {
      const ts = nowTime();

      // Update or keep conversationId
      setConversationId(resp.conversation_id);

      // Add user message
      setMessages((prev) => [
        ...prev,
        {
          id: `user-${Date.now()}`,
          role: 'user',
          text: userText,
          timestamp: ts,
          language,
        },
      ]);

      // Determine action status
      const actionStatus: ConvMessage['actionStatus'] = resp.confirmation_pending
        ? 'pending'
        : resp.action_executed
        ? 'confirmed'
        : undefined;

      // Add assistant message
      const asstMsg: ConvMessage = {
        id: `asst-${Date.now()}`,
        role: 'assistant',
        text: resp.assistant_response,
        timestamp: ts,
        language: (resp.response_language as LanguageCode) || language,
        confirmationPending: resp.confirmation_pending,
        confirmationId: resp.confirmation_id,
        conversationId: resp.conversation_id,
        pendingActionSummary: resp.pending_action_summary,
        actionStatus,
      };
      setMessages((prev) => [...prev, asstMsg]);

      // TTS
      if (ttsEnabled && resp.assistant_response) {
        const locale =
          LANGUAGE_OPTIONS.find((l) => l.code === resp.response_language)?.speechLocale ||
          'en-IN';
        speak(resp.assistant_response, locale);
      }
    },
    [language, ttsEnabled]
  );

  const transcribeRecordedAudio = async (blob: Blob) => {
    if (!businessId || isSubmittingRef.current) return;
    isSubmittingRef.current = true;
    setError(null);
    setUploadDurationMs(null);
    setRecordingState('uploading');
    const uploadStartedAt = performance.now();
    let measuredUploadMs = 0;

    try {
      const result = await transcribeVoiceAudio(
        {
          businessId,
          audioBlob: blob,
          languageHint: language,
        },
        () => {
          measuredUploadMs = performance.now() - uploadStartedAt;
          setUploadDurationMs(measuredUploadMs);
          setRecordingState('transcribing');
        }
      );
      setTranscription(result);
      setTranscriptDraft(result.text);
      retryAudioRef.current = null;
      setVoiceTimings({
        ...result.stage_timings_ms,
        audio_recording_ms: lastRecordingDurationRef.current,
        audio_upload_ms: measuredUploadMs,
      });
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Voice transcription failed. Please retry the recording.'
      );
    } finally {
      setRecordingState('idle');
      isSubmittingRef.current = false;
    }
  };

  // ── Microphone recording ────────────────────────────────────────
  const handleToggleMicrophone = async () => {
    if (!businessId) {
      setError('No active business. Please complete onboarding first.');
      return;
    }

    if (recordingState === 'listening') {
      // Stop recording
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
        mediaRecorderRef.current.stop();
      }
      return;
    }

    if (recordingState !== 'idle' || isStartingRecordingRef.current) return;

    setError(null);
    setLiveTranscript('');
    setTranscription(null);
    setTranscriptDraft('');
    setRecordingDurationMs(0);
    setUploadDurationMs(null);

    isStartingRecordingRef.current = true;
    let stream: MediaStream | null = null;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      streamRef.current = stream;
      setMicPermission('granted');

      const mimeType = [
        'audio/webm;codecs=opus',
        'audio/webm',
        'audio/ogg;codecs=opus',
        'audio/mp4',
      ].find((candidate) => MediaRecorder.isTypeSupported(candidate));
      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);
      const activeStream = stream;
      audioChunksRef.current = [];

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data);
      };

      recorder.onstop = async () => {
        activeStream.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
        if (recordingTimerRef.current) {
          clearInterval(recordingTimerRef.current);
          recordingTimerRef.current = null;
        }
        const stoppedAt = performance.now();
        const durationMs = recordingStartedAtRef.current
          ? stoppedAt - recordingStartedAtRef.current
          : 0;
        recordingStartedAtRef.current = null;
        lastRecordingDurationRef.current = durationMs;
        setRecordingDurationMs(durationMs);

        const blob = new Blob(audioChunksRef.current, {
          type: recorder.mimeType || mimeType || 'audio/webm',
        });
        audioChunksRef.current = [];

        if (durationMs < 1000 || blob.size < 1000) {
          setRecordingState('idle');
          setError(
            'Recording is too short or empty. Record for at least one second and speak clearly.'
          );
          return;
        }

        retryAudioRef.current = blob;
        voiceIdempotencyKeyRef.current = `voice-${Date.now()}`;
        await transcribeRecordedAudio(blob);
      };

      recorder.start(500); // 500ms timeslice
      mediaRecorderRef.current = recorder;
      recordingStartedAtRef.current = performance.now();
      recordingTimerRef.current = setInterval(() => {
        const startedAt = recordingStartedAtRef.current;
        if (startedAt !== null) {
          setRecordingDurationMs(performance.now() - startedAt);
        }
      }, 250);
      setRecordingState('listening');
      setLiveTranscript('Listening… speak now');
    } catch (err) {
      stream?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      setMicPermission('denied');
      setError(
        err instanceof Error
          ? `Could not start microphone recording: ${err.message}`
          : 'Could not start microphone recording. Check microphone permission and browser audio support.'
      );
      setRecordingState('idle');
    } finally {
      isStartingRecordingRef.current = false;
    }
  };

  const handleProcessTranscription = async () => {
    const text = transcriptDraft.trim();
    if (
      !text ||
      !transcription ||
      !businessId ||
      isSubmittingRef.current ||
      recordingState !== 'idle'
    ) {
      return;
    }
    isSubmittingRef.current = true;
    setError(null);
    setRecordingState('processing');
    const processingStartedAt = performance.now();
    try {
      const resp = await sendVoiceChat({
        businessId,
        message: text,
        conversationId,
        language: transcription.detected_language,
        idempotencyKey:
          voiceIdempotencyKeyRef.current || `voice-${Date.now()}`,
      });
      setVoiceTimings((previous) => ({
        ...previous,
        ...resp.stage_timings_ms,
        processing_ms: performance.now() - processingStartedAt,
      }));
      handleVoiceResponse(resp, text);
      setTranscription(null);
      setTranscriptDraft('');
      retryAudioRef.current = null;
      voiceIdempotencyKeyRef.current = null;
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to process the transcription.'
      );
    } finally {
      setRecordingState('idle');
      isSubmittingRef.current = false;
    }
  };

  const handleRetryTranscription = () => {
    if (retryAudioRef.current) {
      void transcribeRecordedAudio(retryAudioRef.current);
    }
  };

  // ── Text / typed command ────────────────────────────────────────
  const handleManualSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const text = manualInput.trim();
    if (!text || recordingState !== 'idle') return;
    if (!businessId) {
      setError('No active business. Please complete onboarding first.');
      return;
    }

    setManualInput('');
    setError(null);
    setVoiceTimings({});
    setRecordingState('processing');

    try {
      const idKey = `chat-${Date.now()}`;
      const resp = await sendVoiceChat({
        businessId: businessId!,
        message: text,
        conversationId,
        language,
        idempotencyKey: idKey,
      });
      handleVoiceResponse(resp, text);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to process command.');
    } finally {
      setRecordingState('idle');
    }
  };

  // ── Suggested commands ──────────────────────────────────────────
  const handleSuggestedCommand = async (command: string) => {
    if (recordingState !== 'idle' || !businessId) return;
    setError(null);
    setVoiceTimings({});
    setRecordingState('processing');

    try {
      const idKey = `chat-${Date.now()}`;
      const resp = await sendVoiceChat({
        businessId: businessId!,
        message: command,
        conversationId,
        language,
        idempotencyKey: idKey,
      });
      handleVoiceResponse(resp, command);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to process command.');
    } finally {
      setRecordingState('idle');
    }
  };

  // ── Confirmation ────────────────────────────────────────────────
  const handleConfirm = async (msg: ConvMessage, confirmed: boolean) => {
    if (!msg.confirmationId || !msg.conversationId || !businessId || isConfirming) return;

    const idKey = `voice-confirm-${msg.conversationId}-${msg.confirmationId}-${confirmed ? 'yes' : 'no'}`;
    setIsConfirming(true);
    try {
      const resp = await confirmVoiceAction({
        businessId,
        conversationId: msg.conversationId,
        confirmationId: msg.confirmationId,
        confirmed,
        idempotencyKey: idKey,
      });

      // Mark message as confirmed/cancelled
      setMessages((prev) =>
        prev.map((m) =>
          m.id === msg.id
            ? { ...m, confirmationPending: false, actionStatus: confirmed ? 'confirmed' : 'cancelled' }
            : m
        )
      );

      // Add assistant follow-up
      const ts = nowTime();
      setMessages((prev) => [
        ...prev,
        {
          id: `asst-confirm-${Date.now()}`,
          role: 'assistant',
          text: resp.assistant_response,
          timestamp: ts,
          language: (resp.response_language as LanguageCode) || language,
          actionExecuted: resp.action_executed,
        },
      ]);

      if (ttsEnabled && resp.assistant_response) {
        const locale =
          LANGUAGE_OPTIONS.find((l) => l.code === resp.response_language)?.speechLocale || 'en-IN';
        speak(resp.assistant_response, locale);
      }

      if (resp.action_executed && confirmed) {
        if (resp.recognized_intent === 'create_sale') {
          await refreshInventoryAndSales();
        }
        pushToast({
          title: 'Action completed',
          description: resp.assistant_response.slice(0, 80),
          variant: 'success',
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Confirmation failed.');
    } finally {
      setIsConfirming(false);
    }
  };

  // ── TTS play button ─────────────────────────────────────────────
  const handleSpeak = (text: string, lang: string) => {
    const locale = LANGUAGE_OPTIONS.find((l) => l.code === lang)?.speechLocale || 'en-IN';
    speak(text, locale);
  };

  // ── Clear chat ──────────────────────────────────────────────────
  const handleClear = () => {
    setMessages([]);
    setConversationId(null);
    setError(null);
    setTranscription(null);
    setTranscriptDraft('');
    retryAudioRef.current = null;
    voiceIdempotencyKeyRef.current = null;
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-[#20332F]">
              Voice Business Assistant
            </h1>
            <Badge variant="teal">AI Powered</Badge>
          </div>
          <p className="mt-1 text-sm text-[#718078]">
            Speak naturally in Telugu, Hindi, or English to record sales, update stock, log expenses, or check dues.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Language Selector */}
          <div className="flex items-center gap-1.5 rounded-lg border border-[#E7E9E3] bg-white px-3 py-1.5 text-xs">
            <Languages className="h-4 w-4 text-[#164E4A]" />
            <label htmlFor="voice-lang-select" className="sr-only">Voice Language</label>
            <select
              id="voice-lang-select"
              value={language}
              onChange={(e) => setLanguage(e.target.value as LanguageCode)}
              className="bg-transparent font-semibold text-[#20332F] focus:outline-none cursor-pointer"
            >
              {LANGUAGE_OPTIONS.map((opt) => (
                <option key={opt.code} value={opt.code}>
                  {opt.nativeName} ({opt.name})
                </option>
              ))}
            </select>
          </div>

          {/* TTS Toggle */}
          <button
            type="button"
            onClick={() => setTtsEnabled((v) => !v)}
            className="flex items-center gap-1.5 rounded-lg border border-[#E7E9E3] bg-white px-3 py-1.5 text-xs font-medium text-[#20332F] hover:bg-[#F8F7F2] cursor-pointer"
            title={ttsEnabled ? 'Disable spoken responses' : 'Enable spoken responses'}
          >
            {ttsEnabled ? <Volume2 className="h-4 w-4 text-[#164E4A]" /> : <VolumeX className="h-4 w-4 text-[#718078]" />}
            {ttsEnabled ? 'Voice On' : 'Voice Off'}
          </button>

          <Button variant="outline" size="sm" onClick={handleClear}>
            <Trash2 className="h-3.5 w-3.5" />
            Clear Chat
          </Button>
        </div>
      </div>

      {/* Info Banner */}
      {!businessId && (
        <div className="flex items-start gap-2.5 rounded-xl border border-[#C85B52]/30 bg-[#FDF1F0] px-4 py-3 text-xs text-[#C85B52]">
          <Info className="mt-0.5 h-4 w-4 shrink-0" />
          <span>No active business found. Please complete <a href="/onboarding" className="underline font-semibold">business onboarding</a> first.</span>
        </div>
      )}

      {error && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-[#C85B52]/30 bg-[#FDF1F0] px-4 py-3 text-xs text-[#C85B52]">
          <div className="flex items-start gap-2.5">
            <Info className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
          {retryAudioRef.current && recordingState === 'idle' && (
            <Button size="sm" variant="outline" onClick={handleRetryTranscription}>
              <RotateCcw className="h-3.5 w-3.5" />
              Retry transcription
            </Button>
          )}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Microphone + Suggested Commands */}
        <div className="space-y-6 lg:col-span-5">
          <Card className="relative overflow-hidden border-[#164E4A]/15 bg-white text-center" padding="lg">
            <div className="mx-auto max-w-sm">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#E5F0E9] px-3 py-1 text-xs font-semibold text-[#164E4A]">
                <Sparkles className="h-3.5 w-3.5" />
                {activeBusiness?.business_name || 'Vyapaar Saathi'} • {t.languageBadge}
              </span>

              <h2 className="mt-4 text-lg font-bold text-[#20332F]">{t.voiceWelcome}</h2>
              <p className="mt-1 text-xs text-[#718078]">{t.voiceSubprompt}</p>

              {/* Central Microphone Control */}
              <div className="relative my-8 flex flex-col items-center justify-center">
                {recordingState === 'listening' && (
                  <span className="animate-voice-ring absolute h-28 w-28 rounded-full bg-[#E6A23C]/35" />
                )}
                <button
                  type="button"
                  onClick={handleToggleMicrophone}
                  disabled={
                    ['uploading', 'transcribing', 'processing'].includes(recordingState) ||
                    !businessId
                  }
                  aria-label={recordingState === 'listening' ? 'Stop voice recording' : 'Start voice recording'}
                  className={`relative z-10 flex h-24 w-24 items-center justify-center rounded-full shadow-lg transition-all cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#164E4A] disabled:opacity-50 disabled:cursor-not-allowed ${
                    recordingState === 'listening'
                      ? 'bg-[#C85B52] text-white scale-105'
                      : recordingState !== 'idle'
                      ? 'bg-[#23766D] text-white opacity-80'
                      : 'bg-[#164E4A] text-white hover:bg-[#23766D]'
                  }`}
                >
                  {recordingState === 'listening' ? (
                    <Square className="h-8 w-8 fill-current" />
                  ) : recordingState !== 'idle' ? (
                    <Loader2 className="h-9 w-9 animate-spin" />
                  ) : (
                    <Mic className="h-9 w-9 text-[#E6A23C]" />
                  )}
                </button>

                {/* Waveform */}
                <div className="mt-5 flex h-8 items-center justify-center gap-1.5">
                  {[0.4, 0.75, 1, 0.65, 0.9, 0.5, 0.85, 0.45, 0.7].map((heightRatio, i) => (
                    <span
                      key={i}
                      className={`w-1.5 rounded-full transition-all ${
                        recordingState === 'listening'
                          ? 'animate-wave-bar bg-[#E6A23C]'
                          :                           recordingState === 'uploading' ||
                          recordingState === 'transcribing' ||
                          recordingState === 'processing'
                          ? 'animate-wave-bar bg-[#23766D]'
                          : 'bg-[#E7E9E3]'
                      }`}
                      style={{
                        height:
                          recordingState === 'idle'
                            ? '8px'
                            : `${Math.round(heightRatio * 28)}px`,
                        animationDelay: `${i * 0.08}s`,
                      }}
                    />
                  ))}
                </div>

                <p className="mt-3 text-xs font-semibold text-[#164E4A]">
                  {recordingState === 'listening'
                    ? `${t.listeningLabel} · ${(recordingDurationMs / 1000).toFixed(1)}s`
                    : recordingState === 'uploading'
                    ? 'Uploading audio…'
                    : recordingState === 'transcribing'
                    ? 'Transcribing audio…'
                    : recordingState === 'processing'
                    ? 'Processing your request…'
                    : t.tapToSpeak}
                </p>

                {recordingState === 'listening' && (
                  <p className="mt-1 text-[11px] text-[#718078]" aria-live="polite">
                    Recording duration: {(recordingDurationMs / 1000).toFixed(1)} seconds
                  </p>
                )}

                {liveTranscript && (
                  <div className="mt-3 w-full rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] px-3 py-2 text-xs text-[#20332F]">
                    {liveTranscript}
                  </div>
                )}

                {transcription && recordingState === 'idle' && (
                  <div className="mt-3 w-full rounded-xl border border-[#164E4A]/20 bg-[#F8F7F2] p-3 text-left">
                    <label
                      htmlFor="voice-transcription-review"
                      className="text-xs font-semibold text-[#164E4A]"
                    >
                      Transcription — review or correct before processing
                    </label>
                    <textarea
                      id="voice-transcription-review"
                      value={transcriptDraft}
                      onChange={(event) => setTranscriptDraft(event.target.value)}
                      rows={3}
                      className="mt-2 w-full resize-y rounded-lg border border-[#E7E9E3] bg-white px-3 py-2 text-xs text-[#20332F] focus:border-[#164E4A] focus:outline-none"
                    />
                    <p className="mt-1 text-[11px] text-[#718078]">
                      Detected: {transcription.detected_language.toUpperCase()}
                      {transcription.duration_seconds
                        ? ` · Audio ${transcription.duration_seconds.toFixed(1)}s`
                        : ''}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-2">
                      <Button
                        size="sm"
                        onClick={handleProcessTranscription}
                        disabled={!transcriptDraft.trim() || recordingState !== 'idle'}
                      >
                        <Send className="h-3.5 w-3.5" />
                        Process transcription
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setTranscription(null);
                          setTranscriptDraft('');
                          retryAudioRef.current = null;
                          voiceIdempotencyKeyRef.current = null;
                        }}
                      >
                        Record again
                      </Button>
                    </div>
                    {uploadDurationMs !== null && (
                      <p className="mt-2 text-[10px] text-[#718078]" aria-live="polite">
                        Upload {((uploadDurationMs || 0) / 1000).toFixed(2)}s
                        {' · '}Whisper load{' '}
                        {((voiceTimings.whisper_model_loading_ms || 0) / 1000).toFixed(2)}s
                        {' · '}Transcription{' '}
                        {((voiceTimings.speech_transcription_ms || 0) / 1000).toFixed(2)}s
                      </p>
                    )}
                  </div>
                )}

                {Object.keys(voiceTimings).length > 0 && !transcription && (
                  <p className="mt-2 text-[10px] text-[#718078]" aria-live="polite">
                    {voiceTimings.ollama_inference_ms !== undefined &&
                      `Ollama ${(
                        voiceTimings.ollama_inference_ms / 1000
                      ).toFixed(2)}s · `}
                    {voiceTimings.intent_extraction_ms !== undefined &&
                      `Intent ${
                        (voiceTimings.intent_extraction_ms / 1000).toFixed(2)
                      }s · `}
                    {voiceTimings.business_product_matching_ms !== undefined &&
                      `Product match ${
                        (
                          voiceTimings.business_product_matching_ms / 1000
                        ).toFixed(2)
                      }s · `}
                    {voiceTimings.total_response_ms !== undefined &&
                      `Backend total ${
                        (voiceTimings.total_response_ms / 1000).toFixed(2)
                      }s`}
                  </p>
                )}

                {micPermission === 'denied' && (
                  <p className="mt-2 text-[11px] text-[#C85B52]">
                    Microphone access denied. Use text input below.
                  </p>
                )}
              </div>

              {/* Text Fallback Input */}
              <form onSubmit={handleManualSubmit} className="flex gap-2">
                <label htmlFor="voice-text-fallback" className="sr-only">Type a command</label>
                <input
                  id="voice-text-fallback"
                  type="text"
                  value={manualInput}
                  onChange={(e) => setManualInput(e.target.value)}
                  placeholder="Or type: I sold 3 sarees for ₹2500 each"
                  className="h-10 flex-1 rounded-xl border border-[#E7E9E3] bg-[#F8F7F2]/60 px-3 text-xs text-[#20332F] focus:border-[#164E4A] focus:bg-white focus:outline-none"
                  disabled={!businessId}
                />
                <Button
                  type="submit"
                  size="md"
                  disabled={!manualInput.trim() || recordingState !== 'idle' || !businessId}
                >
                  <Send className="h-4 w-4" />
                </Button>
              </form>
            </div>
          </Card>

          {/* Suggested Commands */}
          <Card>
            <h3 className="text-sm font-semibold text-[#20332F]">Suggested Voice Commands</h3>
            <p className="mt-0.5 text-xs text-[#718078]">
              Tap any sample to send it to the AI assistant
            </p>
            <div className="mt-3 space-y-2">
              {SUGGESTED_VOICE_COMMANDS.map((item) => (
                <button
                  key={item.command}
                  type="button"
                  disabled={recordingState !== 'idle' || !businessId}
                  onClick={() => handleSuggestedCommand(item.command)}
                  className="flex w-full items-center justify-between gap-3 rounded-xl border border-[#E7E9E3] bg-[#F8F7F2]/60 px-3.5 py-2.5 text-left hover:border-[#164E4A]/40 hover:bg-[#E5F0E9]/40 transition-colors cursor-pointer disabled:opacity-50"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-[#20332F]">"{item.command}"</p>
                    {language === 'te' && (
                      <p className="mt-0.5 text-[11px] text-[#718078]">{item.teluguHint}</p>
                    )}
                  </div>
                  <Badge variant="neutral">{item.intentTag}</Badge>
                </button>
              ))}
            </div>
          </Card>
        </div>

        {/* Right: Conversation History */}
        <Card className="flex flex-col lg:col-span-7 min-h-[560px]" padding="none">
          <div className="flex items-center justify-between border-b border-[#E7E9E3] px-5 py-4">
            <div>
              <h2 className="text-base font-semibold text-[#20332F]">
                Conversation & Action Confirmation
              </h2>
              <p className="text-xs text-[#718078]">
                Every transaction requires your confirmation before updating records
              </p>
            </div>
            <Badge variant="teal">{messages.length} messages</Badge>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-5 max-h-[680px]">
            {messages.map((msg) => {
              const isUser = msg.role === 'user';
              return (
                <div key={msg.id} className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}>
                  <div
                    className={`max-w-[92%] sm:max-w-[85%] rounded-2xl px-4 py-3 ${
                      isUser
                        ? 'rounded-tr-xs bg-[#164E4A] text-white'
                        : 'rounded-tl-xs border border-[#E7E9E3] bg-white text-[#20332F] shadow-xs'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <p className="text-sm leading-relaxed">{msg.text}</p>
                      {!isUser && (
                        <button
                          type="button"
                          onClick={() => handleSpeak(msg.text, msg.language)}
                          className="mt-0.5 shrink-0 rounded-md p-1 text-[#718078] hover:bg-[#F8F7F2] hover:text-[#164E4A] cursor-pointer"
                          title="Listen to response"
                        >
                          <Volume2 className="h-4 w-4" />
                        </button>
                      )}
                    </div>

                    {/* Pending Action Summary */}
                    {msg.pendingActionSummary && msg.actionStatus === 'pending' && (
                      <div className="mt-3 rounded-xl border border-[#E7E9E3] bg-[#F8F7F2] p-3">
                        <p className="mb-2 text-xs font-semibold text-[#164E4A]">Pending Action</p>
                        <div className="space-y-1">
                          {Object.entries(msg.pendingActionSummary).map(([k, v]) => (
                            <div key={k} className="flex justify-between text-xs">
                              <span className="text-[#718078] capitalize">{k.replace(/_/g, ' ')}</span>
                              <span className="font-medium text-[#20332F]">{String(v)}</span>
                            </div>
                          ))}
                        </div>
                        <div className="mt-3 flex gap-2">
                          <button
                            type="button"
                            onClick={() => handleConfirm(msg, true)}
                            disabled={isConfirming}
                            className="flex items-center gap-1.5 rounded-lg bg-[#164E4A] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#23766D] cursor-pointer"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Confirm
                          </button>
                          <button
                            type="button"
                            onClick={() => handleConfirm(msg, false)}
                            disabled={isConfirming}
                            className="flex items-center gap-1.5 rounded-lg border border-[#E7E9E3] px-3 py-1.5 text-xs font-medium text-[#718078] hover:bg-[#F8F7F2] cursor-pointer"
                          >
                            <XCircle className="h-3.5 w-3.5" />
                            Cancel
                          </button>
                        </div>
                      </div>
                    )}

                    {/* Action Status Badges */}
                    {msg.actionStatus === 'confirmed' && (
                      <div className="mt-2 flex items-center gap-1 text-[11px] text-[#36845B]">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Action confirmed and saved
                      </div>
                    )}
                    {msg.actionStatus === 'cancelled' && (
                      <div className="mt-2 flex items-center gap-1 text-[11px] text-[#718078]">
                        <XCircle className="h-3.5 w-3.5" />
                        Action cancelled
                      </div>
                    )}
                  </div>

                  <span className="mt-1 px-1 text-[10px] text-[#718078]">
                    {isUser ? (activeBusiness?.business_name || 'You') : 'Vyapaar Saathi'} • {msg.timestamp}
                  </span>
                </div>
              );
            })}
            <div ref={chatEndRef} />
          </div>
        </Card>
      </div>
    </div>
  );
}
