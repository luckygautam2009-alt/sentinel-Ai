/**
 * Voice Command Registry for Sentinel AI
 * 
 * Add new website shortcuts here!
 * Format: { triggers: ["phrase 1", "phrase 2"], url: "https://..." }
 */
export const WEB_COMMANDS = [
  { triggers: ["open youtube"], url: "https://youtube.com" },
  { triggers: ["open chatgpt"], url: "https://chatgpt.com" },
  { triggers: ["open claude"], url: "https://claude.ai" },
  { triggers: ["open physics wallah", "open pw"], url: "https://www.pw.live" },
  { triggers: ["open google"], url: "https://google.com" },
  { triggers: ["open gmail"], url: "https://mail.google.com" },
  { triggers: ["open whatsapp"], url: "https://web.whatsapp.com" },
  { triggers: ["open instagram"], url: "https://instagram.com" },
];

/**
 * Parses spoken transcript text and executes matched actions (browser tabs, app controls, or fallback search).
 * Returns true if a command was executed, false if it should be treated as a normal prompt input.
 */
export function handleVoiceCommand(transcript, { onDemoOverride, onSubmit, onClear }) {
  const lower = transcript.trim().toLowerCase();

  // 1. Match known website commands
  for (const cmd of WEB_COMMANDS) {
    if (cmd.triggers.some((t) => lower === t.toLowerCase())) {
      window.open(cmd.url, "_blank");
      return true;
    }
  }

  // 2. Match app control commands
  if (lower === "submit") {
    if (onSubmit) onSubmit();
    return true;
  }
  if (lower === "clear") {
    if (onClear) onClear();
    return true;
  }
  if (lower === "force offline") {
    if (onDemoOverride) onDemoOverride("offline");
    return true;
  }
  if (lower === "force online") {
    if (onDemoOverride) onDemoOverride("online");
    return true;
  }
  if (lower === "force degraded") {
    if (onDemoOverride) onDemoOverride("degraded");
    return true;
  }

  // 3. Fallback for "open <term>" not in known list -> Google search in new tab
  if (lower.startsWith("open ")) {
    const searchTerm = lower.slice(5).trim();
    if (searchTerm) {
      window.open(`https://google.com/search?q=${encodeURIComponent(searchTerm)}`, "_blank");
      return true;
    }
  }

  // Return false if transcript is not a command (places text in prompt input for user review)
  return false;
}
