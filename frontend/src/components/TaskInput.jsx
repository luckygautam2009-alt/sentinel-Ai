import { useState, useRef, useEffect } from "react";
import { parseDocument, transcribeVoice } from "../api/client";

const VS = { IDLE: "idle", LISTENING: "listening", TRANSCRIBING: "transcribing", PROCESSING: "processing", DONE: "done" };

/* ── Mic waveform — only shown while LISTENING ─────────────────────────── */
function Waveform() {
  return (
    <span className="flex items-end gap-0.5 h-4" aria-hidden="true">
      {[0, 1, 2, 3, 4].map(i => (
        <span
          key={i}
          className="wave-bar bg-red-400"
          style={{ animationDelay: `${i * 0.12}s` }}
        />
      ))}
    </span>
  );
}

/* ── Priority selector ──────────────────────────────────────────────────── */
const PRIORITIES = [
  { value: "low",      label: "Low",      color: "text-slate-400" },
  { value: "normal",   label: "Normal",   color: "text-sky-400" },
  { value: "high",     label: "High",     color: "text-amber-400" },
  { value: "critical", label: "Critical", color: "text-red-400" },
];

/**
 * TaskInput — redesigned with waveform mic state, cleaner affordance,
 * preserving 100% of the original voice + document logic.
 */
function TaskInput({ onSubmit }) {
  const [prompt,        setPrompt]        = useState("");
  const [priority,      setPriority]      = useState("normal");
  const [isSubmitting,  setIsSubmitting]  = useState(false);
  const [isParsingDoc,  setIsParsingDoc]  = useState(false);
  const [attachedDoc,   setAttachedDoc]   = useState(null);
  const [validationErr, setValidationErr] = useState("");
  const [voiceHint,     setVoiceHint]     = useState("");
  const [voiceState,    setVoiceState]    = useState(VS.IDLE);
  const [voiceResult,   setVoiceResult]   = useState(null);
  const [ttsEnabled,    setTtsEnabled]    = useState(false);

  const mediaRecorderRef = useRef(null);
  const mediaStreamRef   = useRef(null);
  const audioChunksRef   = useRef([]);
  const recognitionRef   = useRef(null);
  const autoStopRef      = useRef(null);
  const fileInputRef     = useRef(null);

  const isListening = voiceState === VS.LISTENING;
  const isBusy      = voiceState !== VS.IDLE;

  useEffect(() => () => _cleanup(), []);

  function _cleanup() {
    if (autoStopRef.current) { clearTimeout(autoStopRef.current); autoStopRef.current = null; }
    try { mediaStreamRef.current?.getTracks().forEach(t => t.stop()); } catch {}
    mediaStreamRef.current = null;
    try { if (mediaRecorderRef.current?.state === "recording") mediaRecorderRef.current.stop(); } catch {}
    mediaRecorderRef.current = null;
    try { recognitionRef.current?.abort(); } catch {}
    recognitionRef.current = null;
  }

  /* ── Document / image attach ────────────────────────────────────────── */
  async function handleFileSelect(e) {
    const file = e.target.files?.[0];
    if (!file) return;

    const ext = file.name.split(".").pop().toLowerCase();
    const isImage = ["jpg", "jpeg", "png", "webp"].includes(ext);

    if (isImage) {
      setIsParsingDoc(true);
      setValidationErr("");
      try {
        const reader = new FileReader();
        reader.onload = () => {
          const b64 = reader.result.split(",")[1];
          const mt  = file.type || `image/${ext === "jpg" ? "jpeg" : ext}`;
          setAttachedDoc({ isImage: true, filename: file.name, base64Data: b64, mediaType: mt, sizeKb: Math.round(file.size / 1024) });
          setIsParsingDoc(false);
        };
        reader.onerror = () => { setValidationErr("Failed to read image file."); setIsParsingDoc(false); };
        reader.readAsDataURL(file);
      } catch (err) {
        setValidationErr(`Image error: ${err.message}`);
        setIsParsingDoc(false);
      } finally {
        if (fileInputRef.current) fileInputRef.current.value = "";
      }
      return;
    }

    setIsParsingDoc(true);
    setValidationErr("");
    try {
      const parsed = await parseDocument(file);
      setAttachedDoc({ ...parsed, isImage: false });
    } catch (err) {
      setValidationErr(`Parse error: ${err.message}`);
    } finally {
      setIsParsingDoc(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  /* ── Voice input ─────────────────────────────────────────────────────── */
  async function handleVoiceInput() {
    if (voiceState === VS.LISTENING) {
      mediaRecorderRef.current?.state === "recording"
        ? mediaRecorderRef.current.stop()
        : recognitionRef.current?.stop();
      return;
    }
    if (isBusy) return;

    _cleanup();
    setVoiceResult(null);
    setValidationErr("");
    setVoiceHint("");

    if (navigator.mediaDevices?.getUserMedia) {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaStreamRef.current = stream;

        const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
          ? "audio/webm;codecs=opus"
          : MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "audio/ogg";

        const recorder = new MediaRecorder(stream, { mimeType });
        mediaRecorderRef.current = recorder;
        audioChunksRef.current   = [];

        // AudioContext Web Audio API VAD (Silence Detector)
        let audioCtx = null;
        let vadInterval = null;
        try {
          audioCtx = new (window.AudioContext || window.webkitAudioContext)();
          const source = audioCtx.createMediaStreamSource(stream);
          const analyser = audioCtx.createAnalyser();
          analyser.fftSize = 512;
          source.connect(analyser);

          const pData = new Uint8Array(analyser.frequencyBinCount);
          let hasSpoken = false;
          let silenceStart = null;

          vadInterval = setInterval(() => {
            if (recorder.state !== "recording") {
              clearInterval(vadInterval);
              try { audioCtx.close(); } catch (e) {}
              return;
            }
            analyser.getByteFrequencyData(pData);
            let sum = 0;
            for (let i = 0; i < pData.length; i++) sum += pData[i];
            const avgVolume = sum / pData.length;

            if (avgVolume > 12) {
              hasSpoken = true;
              silenceStart = null;
            } else if (hasSpoken) {
              if (!silenceStart) silenceStart = Date.now();
              else if (Date.now() - silenceStart > 1200) {
                console.log("[VAD] Silence detected (1.2s after speech) — auto-stopping recording");
                clearInterval(vadInterval);
                try { audioCtx.close(); } catch (e) {}
                if (recorder.state === "recording") recorder.stop();
              }
            }
          }, 100);
        } catch (e) {
          console.warn("[VAD] Web Audio API VAD setup notice:", e);
        }

        recorder.ondataavailable = e => { if (e.data?.size > 0) audioChunksRef.current.push(e.data); };

        recorder.onstop = async () => {
          if (vadInterval) clearInterval(vadInterval);
          if (audioCtx) { try { audioCtx.close(); } catch (e) {} }
          if (autoStopRef.current) { clearTimeout(autoStopRef.current); autoStopRef.current = null; }
          mediaStreamRef.current?.getTracks().forEach(t => t.stop());
          mediaStreamRef.current = null;

          setVoiceState(VS.TRANSCRIBING);
          try {
            const blob = new Blob(audioChunksRef.current, { type: mimeType });
            if (blob.size < 1000) {
              setVoiceHint("Didn't catch that clearly, please try again.");
              setVoiceState(VS.IDLE);
              setTimeout(() => setVoiceHint(""), 3500);
              return;
            }

            const ext2  = mimeType.includes("webm") ? "webm" : "ogg";
            const result = await transcribeVoice(blob, `voice_input.${ext2}`);

            if (!result.transcript?.trim()) {
              setVoiceHint("Didn't catch that clearly, please try again.");
              setVoiceState(VS.IDLE);
              setTimeout(() => setVoiceHint(""), 3500);
              return;
            }

            if (result.is_system_action) {
              setVoiceState(VS.PROCESSING);
              setVoiceResult({
                text: result.action_result,
                intent: result.action_meta?.intent ?? "SYSTEM_ACTION",
                success: result.action_meta?.success ?? false,
              });
              setVoiceState(VS.DONE);
              setTimeout(() => { setVoiceState(VS.IDLE); setVoiceResult(null); }, 4000);
            } else {
              setVoiceState(VS.PROCESSING);
              setPrompt(result.transcript);
              await _submitTask(result.transcript, priority, attachedDoc);
              setVoiceState(VS.DONE);
              setTimeout(() => setVoiceState(VS.IDLE), 1500);
            }
          } catch (err) {
            console.warn("[VOICE] Local Whisper failed, trying WebSpeech:", err);
            _tryWebSpeech();
          }
        };

        recorder.start(200);
        setVoiceState(VS.LISTENING);
        autoStopRef.current = setTimeout(() => {
          if (recorder.state === "recording") recorder.stop();
        }, 7000);
        return;
      } catch (err) {
        if (err.name === "NotAllowedError" || err.name === "PermissionDeniedError") {
          setValidationErr("Microphone permission required. Please allow mic access in your browser.");
          return;
        }
        _tryWebSpeech();
        return;
      }
    }

    _tryWebSpeech();
  }

  function _tryWebSpeech() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      setValidationErr("Voice input not supported in this browser. Use Chrome, Edge, or Safari.");
      return;
    }
    const r = new SR();
    recognitionRef.current = r;
    r.lang = "en-IN";
    r.continuous = false;
    r.interimResults = false;
    r.maxAlternatives = 1;

    r.onstart  = () => setVoiceState(VS.LISTENING);
    r.onresult = e => {
      const t = e.results[0][0].transcript.trim();
      setVoiceState(VS.PROCESSING);
      setPrompt(t);
      _submitTask(t, priority, attachedDoc);
      setVoiceState(VS.DONE);
      setTimeout(() => setVoiceState(VS.IDLE), 1500);
    };
    r.onerror  = e => {
      setVoiceState(VS.IDLE);
      if (e.error === "no-speech") {
        setVoiceHint("No speech detected — try again.");
        setTimeout(() => setVoiceHint(""), 3500);
      } else if (e.error !== "aborted") {
        setValidationErr(`Voice error: ${e.error}`);
      }
    };
    r.onend = () => { recognitionRef.current = null; if (voiceState === VS.LISTENING) setVoiceState(VS.IDLE); };
    r.start();
  }

  /* ── Submit logic ───────────────────────────────────────────────────── */
  async function _submitTask(currentPrompt, currentPriority, doc) {
    if (!currentPrompt.trim() && !doc) {
      setValidationErr("Enter a prompt or attach a file before submitting.");
      return;
    }
    setValidationErr("");
    setVoiceHint("");
    setIsSubmitting(true);

    try {
      let finalPrompt = currentPrompt.trim();
      let imageData = null;
      let imageMediaType = null;

      if (doc?.isImage) {
        imageData      = doc.base64Data;
        imageMediaType = doc.mediaType;
        if (!finalPrompt) finalPrompt = "Please analyze and describe what is shown in this image, extracting any text or key elements.";
      } else if (doc) {
        const userQ = finalPrompt || "Please summarize the main points of this document.";
        finalPrompt = `SYSTEM:\nYou are Sentinel AI. Answer the user's question thoroughly and directly based on the provided document content. Never state that you cannot access the document.\n\nDOCUMENT CONTENT:\n[Filename: ${doc.filename}]\n${doc.text}\n\nUSER QUESTION:\n${userQ}`;
      }

      const result = await onSubmit(finalPrompt, currentPriority, imageData, imageMediaType);
      setPrompt("");
      setAttachedDoc(null);
      if (ttsEnabled && result?.result) _speak(result.result);
    } catch (err) {
      setValidationErr(err.message || "Failed to submit task.");
    } finally {
      setIsSubmitting(false);
    }
  }

  function _speak(text) {
    const s = window.speechSynthesis;
    if (!s) return;
    s.cancel();
    const u = new SpeechSynthesisUtterance(text.slice(0, 400));
    u.rate = 0.95;
    s.speak(u);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    await _submitTask(prompt, priority, attachedDoc);
  }

  /* ── Mic button label ────────────────────────────────────────────────── */
  const MIC_LABELS = {
    [VS.LISTENING]:    "Stop",
    [VS.TRANSCRIBING]: "Transcribing…",
    [VS.PROCESSING]:   "Executing…",
    [VS.DONE]:         "Done",
  };

  const prioConfig = PRIORITIES.find(p => p.value === priority) ?? PRIORITIES[1];

  return (
    <div className="flex flex-col gap-3">

      {/* ── Voice state banner ─────────────────────────────────────── */}
      {voiceState !== VS.IDLE && (
        <div className={`flex items-center gap-3 px-3.5 py-2.5 rounded-xl border text-xs font-semibold transition animate-slide-in ${
          voiceState === VS.LISTENING    ? "bg-red-950/60 border-red-700/50 text-red-300" :
          voiceState === VS.TRANSCRIBING ? "bg-indigo-950/60 border-indigo-700/50 text-indigo-300" :
          voiceState === VS.PROCESSING   ? "bg-amber-950/60 border-amber-700/50 text-amber-300" :
                                           "bg-emerald-950/60 border-emerald-700/50 text-emerald-300"
        }`}>
          {voiceState === VS.LISTENING ? (
            <><Waveform /><span className="ml-1">Listening…</span><span className="ml-auto text-xs opacity-50">Click mic to stop</span></>
          ) : (
            <><span className="animate-pulse">●</span><span>{MIC_LABELS[voiceState]}</span></>
          )}
        </div>
      )}

      {/* ── Voice hint ─────────────────────────────────────────────── */}
      {voiceHint && voiceState === VS.IDLE && (
        <div className="flex items-center justify-between px-3.5 py-2 rounded-lg bg-slate-900/80 border border-slate-700/50 text-xs text-slate-400">
          <span>🎙️ {voiceHint}</span>
          <button onClick={() => setVoiceHint("")} className="opacity-50 hover:opacity-100 ml-3">✕</button>
        </div>
      )}

      {/* ── System action result chip ──────────────────────────────── */}
      {voiceResult && (
        <div className={`flex items-center gap-2 px-3.5 py-2.5 rounded-xl border text-xs animate-slide-in ${
          voiceResult.success ? "bg-emerald-950/70 border-emerald-700/50 text-emerald-300" : "bg-red-950/70 border-red-700/50 text-red-300"
        }`}>
          <span className="text-base">{voiceResult.success ? "✅" : "⚠️"}</span>
          <span className="font-semibold flex-1">{voiceResult.text}</span>
          <span className="opacity-40 font-mono text-[10px]">{voiceResult.intent}</span>
        </div>
      )}

      {/* ── Attached file chip ─────────────────────────────────────── */}
      {attachedDoc && (
        <div className="flex items-center gap-2 px-3 py-2 rounded-lg border border-slate-700/50 bg-slate-900/60 text-xs text-slate-300 w-fit max-w-full animate-slide-in">
          <span className="text-base">{attachedDoc.isImage ? "🖼️" : "📄"}</span>
          <span className="font-semibold text-emerald-400 truncate max-w-xs">{attachedDoc.filename}</span>
          <span className="text-slate-500">
            {attachedDoc.isImage
              ? `${attachedDoc.sizeKb} KB`
              : `${attachedDoc.char_count} chars${attachedDoc.extraction_method ? ` · ${attachedDoc.extraction_method}` : ""}`}
          </span>
          <button onClick={() => setAttachedDoc(null)} className="ml-1 text-slate-500 hover:text-white transition">✕</button>
        </div>
      )}

      {/* ── Parse loading ──────────────────────────────────────────── */}
      {isParsingDoc && (
        <div className="flex items-center gap-2 px-3 py-2 text-xs text-slate-400">
          <span className="animate-spin">⏳</span>
          <span>Processing document…</span>
        </div>
      )}

      {/* ── Main input row ─────────────────────────────────────────── */}
      <form onSubmit={handleSubmit} className="flex flex-col gap-2">

        {/* Text input + icon buttons */}
        <div
          className={`flex items-center gap-2 rounded-xl px-3 py-2.5 border transition focus-within:ring-2 ${
            validationErr
              ? "border-red-600/60 bg-red-950/10 focus-within:ring-red-500/30"
              : "border-slate-700/60 bg-slate-900/60 focus-within:ring-emerald-500/25 focus-within:border-emerald-600/50"
          }`}
          style={{ backdropFilter: "blur(8px)" }}
        >
          <input
            type="text"
            value={prompt}
            onChange={e => { setPrompt(e.target.value); if (validationErr) setValidationErr(""); }}
            placeholder='Try: "open whatsapp", "play kesariya", "volume 40%", "brightness kam karo"'
            className="flex-1 bg-transparent text-sm text-white placeholder-slate-600 outline-none"
          />

          <div className="flex items-center gap-1 flex-shrink-0">
            {/* File attach */}
            <input type="file" ref={fileInputRef} accept=".txt,.md,.pdf,.jpg,.jpeg,.png,.webp" onChange={handleFileSelect} className="hidden" />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isParsingDoc}
              title="Attach file (PDF, TXT, Image)"
              className="w-8 h-8 flex items-center justify-center rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition disabled:opacity-30 text-sm"
            >
              📎
            </button>

            {/* Mic button */}
            <button
              type="button"
              onClick={handleVoiceInput}
              disabled={voiceState === VS.TRANSCRIBING || voiceState === VS.PROCESSING}
              title={isListening ? "Click to stop recording" : "Voice input"}
              className={`w-8 h-8 flex items-center justify-center rounded-lg transition text-sm ${
                voiceState === VS.LISTENING
                  ? "bg-red-500/20 text-red-400 border border-red-500/50 animate-pulse"
                  : voiceState !== VS.IDLE
                  ? "text-amber-400 opacity-60"
                  : "text-slate-400 hover:text-white hover:bg-slate-800"
              }`}
            >
              🎤
            </button>

            {/* Divider */}
            <div className="w-px h-5 bg-slate-700/70 mx-0.5" />

            {/* Priority picker */}
            <select
              value={priority}
              onChange={e => setPriority(e.target.value)}
              className={`bg-transparent text-xs font-semibold outline-none cursor-pointer pr-1 ${prioConfig.color}`}
            >
              {PRIORITIES.map(p => (
                <option key={p.value} value={p.value} className="bg-slate-900 text-white">{p.label}</option>
              ))}
            </select>
          </div>
        </div>

        {/* Action row */}
        <div className="flex items-center justify-between gap-2">
          {/* Hint text */}
          <p className="text-[11px] text-slate-600 leading-snug flex-1 min-w-0">
            🎤 Voice &amp; text commands · 📎 PDF, images &amp; text docs supported
          </p>

          <div className="flex items-center gap-2 flex-shrink-0">
            {/* TTS toggle */}
            <button
              type="button"
              onClick={() => setTtsEnabled(v => !v)}
              title="Toggle voice responses"
              className={`px-2.5 py-1 rounded-full border text-[11px] font-medium transition ${
                ttsEnabled
                  ? "bg-indigo-950/80 border-indigo-700/50 text-indigo-300"
                  : "bg-transparent border-slate-800 text-slate-600 hover:text-slate-400"
              }`}
            >
              🔊 TTS
            </button>

            {/* Submit */}
            <button
              type="submit"
              disabled={isSubmitting || isParsingDoc}
              className="flex items-center gap-2 px-5 py-2 rounded-xl text-sm font-semibold text-white transition disabled:opacity-50 disabled:cursor-not-allowed"
              style={{
                background: isSubmitting
                  ? "rgba(52,211,153,0.4)"
                  : "linear-gradient(135deg, #10b981, #059669)",
                boxShadow: isSubmitting ? "none" : "0 0 16px rgba(16,185,129,0.3), 0 2px 8px rgba(0,0,0,0.4)",
              }}
            >
              {isSubmitting ? (
                <>
                  <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
                  </svg>
                  Sending…
                </>
              ) : (
                <>Submit Task</>
              )}
            </button>
          </div>
        </div>
      </form>

      {/* ── Validation error ────────────────────────────────────────── */}
      {validationErr && (
        <div className="flex items-center justify-between gap-2 px-3.5 py-2.5 rounded-xl bg-red-950/50 border border-red-800/50 text-xs text-red-300 animate-slide-in">
          <div className="flex items-center gap-2">
            <span>⚠️</span>
            <span>{validationErr}</span>
          </div>
          <button onClick={() => setValidationErr("")} className="opacity-50 hover:opacity-100 font-bold px-1">✕</button>
        </div>
      )}
    </div>
  );
}

export default TaskInput;