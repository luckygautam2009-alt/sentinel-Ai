import { useState, useRef } from "react";
import { parseDocument } from "../api/client";
import { handleVoiceCommand } from "../utils/voiceCommands";

/**
 * Form to submit a new task with Voice input (Web Speech API) and Document upload (.txt, .md, .pdf).
 */
function TaskInput({ onSubmit, onDemoOverride }) {
  const [prompt, setPrompt] = useState("");
  const [priority, setPriority] = useState("normal");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isParsingDoc, setIsParsingDoc] = useState(false);
  const [attachedDoc, setAttachedDoc] = useState(null);
  const [isListening, setIsListening] = useState(false);
  const [validationError, setValidationError] = useState("");

  const fileInputRef = useRef(null);

  async function handleFileSelect(e) {
    const file = e.target.files?.[0];
    if (!file) return;

    const ext = file.name.split(".").pop().toLowerCase();
    const isImage = ["jpg", "jpeg", "png", "webp"].includes(ext);

    if (isImage) {
      setIsParsingDoc(true);
      setValidationError("");
      try {
        const reader = new FileReader();
        reader.onload = () => {
          const resultStr = reader.result;
          const base64Data = resultStr.split(",")[1];
          const mediaType = file.type || `image/${ext === "jpg" ? "jpeg" : ext}`;
          setAttachedDoc({
            isImage: true,
            filename: file.name,
            base64Data,
            mediaType,
            sizeKb: Math.round(file.size / 1024),
          });
          setIsParsingDoc(false);
        };
        reader.onerror = () => {
          setValidationError("Failed to read image file.");
          setIsParsingDoc(false);
        };
        reader.readAsDataURL(file);
      } catch (err) {
        setValidationError(`Image read error: ${err.message}`);
        setIsParsingDoc(false);
      } finally {
        if (fileInputRef.current) fileInputRef.current.value = "";
      }
      return;
    }

    // Text document handling (.txt, .md, .pdf)
    setIsParsingDoc(true);
    setValidationError("");
    try {
      const parsed = await parseDocument(file);
      setAttachedDoc({ ...parsed, isImage: false });
    } catch (err) {
      const msg = err.message || "Failed to parse document.";
      setValidationError(msg.startsWith("Document parse error:") ? msg : `Document parse error: ${msg}`);
    } finally {
      setIsParsingDoc(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  function handleVoiceInput() {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
      setValidationError("Web Speech API is not supported in this browser.");
      return;
    }

    if (isListening) return;

    try {
      const recognition = new SpeechRecognition();
      recognition.lang = "en-US";
      recognition.interimResults = false;
      recognition.maxAlternatives = 1;

      recognition.onstart = () => setIsListening(true);
      recognition.onend = () => setIsListening(false);
      recognition.onerror = (e) => {
        setIsListening(false);
        setValidationError(`Voice recognition error: ${e.error}`);
      };

      recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript.trim();

        const wasHandled = handleVoiceCommand(transcript, {
          onDemoOverride,
          onSubmit: () => {
            if (prompt.trim() || attachedDoc) {
              submitTaskInternal(prompt, priority, attachedDoc);
            }
          },
          onClear: () => {
            setPrompt("");
            setAttachedDoc(null);
            setValidationError("");
          },
        });

        if (!wasHandled) {
          // If transcript was not a voice command, populate the prompt input for user review
          setPrompt(transcript);
        }
      };

      recognition.start();
    } catch (err) {
      setIsListening(false);
      setValidationError(`Voice error: ${err.message}`);
    }
  }

  async function submitTaskInternal(currentPrompt, currentPriority, doc) {
    if (!currentPrompt.trim() && !doc) {
      setValidationError("Please enter a prompt or attach a document/image before submitting.");
      return;
    }

    setValidationError("");
    setIsSubmitting(true);

    try {
      let finalPrompt = currentPrompt.trim();
      let imageData = null;
      let imageMediaType = null;

      if (doc?.isImage) {
        imageData = doc.base64Data;
        imageMediaType = doc.mediaType;
        if (!finalPrompt) {
          finalPrompt = "Please analyze and describe this attached image.";
        }
      } else if (doc) {
        finalPrompt = `[Attached Document: ${doc.filename}]\n${doc.text}\n\n[User Prompt]: ${
          finalPrompt || "Please summarize or analyze the attached document."
        }`;
      }

      await onSubmit(finalPrompt, currentPriority, imageData, imageMediaType);
      setPrompt("");
      setAttachedDoc(null);
    } catch (err) {
      setValidationError(err.message || "Failed to submit task.");
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    await submitTaskInternal(prompt, priority, attachedDoc);
  }

  return (
    <div className="flex flex-col gap-2">
      {/* Attached Document or Image Chip */}
      {attachedDoc && (
        <div className="flex items-center gap-2 bg-slate-900 border border-slate-700/80 rounded-lg px-3 py-1.5 text-xs text-slate-300 w-fit">
          <span>{attachedDoc.isImage ? "🖼️" : "📄"}</span>
          <span className="font-medium text-emerald-400">{attachedDoc.filename}</span>
          <span className="text-slate-500">
            {attachedDoc.isImage
              ? `(${attachedDoc.sizeKb} KB — requires Cloud LLM)`
              : `(${attachedDoc.char_count} chars${attachedDoc.truncated ? ", truncated" : ""})`}
          </span>
          <button
            type="button"
            onClick={() => setAttachedDoc(null)}
            className="ml-2 text-slate-400 hover:text-white"
          >
            ✕
          </button>
        </div>
      )}

      <form onSubmit={handleSubmit} className="flex gap-2">
        <div className="relative flex-1 flex items-center">
          <input
            type="text"
            value={prompt}
            onChange={(e) => {
              setPrompt(e.target.value);
              if (validationError) setValidationError("");
            }}
            placeholder="Ask Sentinel AI something or attach document/image..."
            className={`w-full pl-4 pr-20 py-2.5 rounded-lg bg-slate-900 text-white placeholder-slate-500 border ${
              validationError
                ? "border-red-500 focus:ring-1 focus:ring-red-500"
                : "border-slate-800 focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500"
            } focus:outline-none transition text-sm`}
          />

          <div className="absolute right-2 flex items-center gap-1">
            {/* File Upload Button */}
            <input
              type="file"
              ref={fileInputRef}
              accept=".txt,.md,.pdf,.jpg,.jpeg,.png,.webp"
              onChange={handleFileSelect}
              className="hidden"
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isParsingDoc}
              title="Attach Document (.txt, .md, .pdf) or Image (.jpg, .png) — images require Cloud LLM"
              className="p-1.5 text-slate-400 hover:text-white hover:bg-slate-800 rounded transition disabled:opacity-50"
            >
              {isParsingDoc ? (
                <span className="animate-spin text-xs">⏳</span>
              ) : (
                <span>📎</span>
              )}
            </button>

            {/* Voice Input Mic Button */}
            <button
              type="button"
              onClick={handleVoiceInput}
              title="Voice Commands (Web Speech API)"
              className={`p-1.5 rounded transition ${
                isListening
                  ? "bg-red-500/20 text-red-400 animate-pulse border border-red-500/50"
                  : "text-slate-400 hover:text-white hover:bg-slate-800"
              }`}
            >
              🎤
            </button>
          </div>
        </div>

        <select
          value={priority}
          onChange={(e) => setPriority(e.target.value)}
          className="px-3 py-2.5 rounded-lg bg-slate-900 text-slate-200 border border-slate-800 text-sm focus:outline-none focus:border-emerald-500 cursor-pointer"
        >
          <option value="low">Low Priority</option>
          <option value="normal">Normal Priority</option>
          <option value="high">High Priority</option>
          <option value="critical">Critical Priority</option>
        </select>

        <button
          type="submit"
          disabled={isSubmitting || isParsingDoc}
          className="px-6 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 disabled:cursor-not-allowed text-white font-medium text-sm transition shadow-lg shadow-emerald-950/40 flex items-center gap-2"
        >
          {isSubmitting ? (
            <>
              <svg className="animate-spin h-4 w-4 text-white" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
              </svg>
              <span>Sending...</span>
            </>
          ) : (
            <span>Submit Task</span>
          )}
        </button>
      </form>

      <div className="flex items-center justify-between px-1 mt-0.5">
        <p className="text-[11px] text-slate-500">
          💡 Supports text files (.txt, .md, text PDFs) & images (.jpg, .png, .webp — requires Cloud LLM).
        </p>
      </div>

      {validationError && (
        <div className="text-xs text-red-400 mt-1 pl-2.5 pr-2 py-1.5 flex items-center justify-between bg-red-950/40 border border-red-900/50 rounded-lg">
          <div className="flex items-center gap-1.5 leading-snug">
            <span>⚠️</span>
            <span>{validationError}</span>
          </div>
          <button
            type="button"
            onClick={() => setValidationError("")}
            className="text-slate-400 hover:text-white font-bold ml-3 px-1"
            title="Dismiss"
          >
            ✕
          </button>
        </div>
      )}
    </div>
  );
}

export default TaskInput;