import { useState } from "react";

/**
 * Form to submit a new task. Calls onSubmit(prompt, priority) when
 * the user clicks Submit — the parent component owns what happens next.
 */
function TaskInput({ onSubmit }) {
  const [prompt, setPrompt] = useState("");
  const [priority, setPriority] = useState("normal");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [validationError, setValidationError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    if (!prompt.trim()) {
      setValidationError("Please enter a prompt before submitting.");
      return;
    }

    setValidationError("");
    setIsSubmitting(true);
    try {
      await onSubmit(prompt, priority);
      setPrompt("");
    } catch (err) {
      setValidationError(err.message || "Failed to submit task.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="flex flex-col gap-1">
      <form onSubmit={handleSubmit} className="flex gap-2">
        <div className="relative flex-1">
          <input
            type="text"
            value={prompt}
            onChange={(e) => {
              setPrompt(e.target.value);
              if (validationError) setValidationError("");
            }}
            placeholder="Ask Sentinel AI something..."
            className={`w-full px-4 py-2.5 rounded-lg bg-slate-900 text-white placeholder-slate-500 border ${
              validationError
                ? "border-red-500 focus:ring-1 focus:ring-red-500"
                : "border-slate-800 focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500"
            } focus:outline-none transition text-sm`}
          />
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
          disabled={isSubmitting}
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
      {validationError && (
        <p className="text-xs text-red-400 mt-1 pl-1 flex items-center gap-1">
          <span>⚠️</span> {validationError}
        </p>
      )}
    </div>
  );
}

export default TaskInput;