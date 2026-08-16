/**
 * Voice Command Registry for Sentinel AI
 * 
 * Add new website shortcuts here!
 * Format: { triggers: ["keyword 1", "keyword 2"], url: "https://..." }
 */
export const WEB_COMMANDS = [
  { triggers: ["youtube", "you tube"], url: "https://youtube.com" },
  { triggers: ["chatgpt", "chat gpt", "chat-gpt", "gpt"], url: "https://chatgpt.com" },
  { triggers: ["claude", "claud"], url: "https://claude.ai" },
  { triggers: ["physics wallah", "physicswallah", "pw"], url: "https://www.pw.live" },
  { triggers: ["google"], url: "https://google.com" },
  { triggers: ["gmail", "google mail"], url: "https://mail.google.com" },
  { triggers: ["whatsapp", "whats app", "whats-app"], url: "https://web.whatsapp.com" },
  { triggers: ["instagram", "insta"], url: "https://instagram.com" },
];

/**
 * Parses spoken transcript text and executes matched actions (browser tabs, app controls, or fallback search).
 * Returns true if a command was executed, false if it should be treated as a normal prompt input.
 */
export function handleVoiceCommand(transcript, { onDemoOverride, onSubmit, onClear }) {
  if (!transcript || typeof transcript !== "string") return false;

  console.log("Raw transcript:", transcript);

  // Clean transcript: lowercase, trim, and strip trailing punctuation (. , ! ?)
  const cleaned = transcript.toLowerCase().trim().replace(/[.,!?]+$/, "").trim();

  // Detect open action prefix ("open", "launch", "go to")
  const isOpenAction = /^(open|launch|go to)\s+/.test(cleaned);
  const targetQuery = cleaned.replace(/^(open|launch|go to)\s+/, "").trim();

  // 1. Match known website commands with forgiving logic
  for (const cmd of WEB_COMMANDS) {
    const matched = cmd.triggers.some((trigger) => {
      const lowerTrig = trigger.toLowerCase();
      // Match exact trigger or "open <trigger>"
      if (cleaned === lowerTrig || cleaned === `open ${lowerTrig}`) return true;
      // If open action used, match query against trigger
      if (isOpenAction && (targetQuery === lowerTrig || targetQuery.includes(lowerTrig) || lowerTrig.includes(targetQuery))) {
        return true;
      }
      return false;
    });

    if (matched) {
      console.log(`Matched website command for [${transcript}]: opening ${cmd.url}`);
      window.open(cmd.url, "_blank");
      return true;
    }
  }

  // 2. Match app control commands
  if (cleaned === "submit" || cleaned === "send") {
    if (onSubmit) onSubmit();
    return true;
  }
  if (cleaned === "clear" || cleaned === "reset input") {
    if (onClear) onClear();
    return true;
  }
  if (cleaned.includes("force offline") || cleaned === "offline mode") {
    if (onDemoOverride) onDemoOverride("offline");
    return true;
  }
  if (cleaned.includes("force online") || cleaned === "online mode") {
    if (onDemoOverride) onDemoOverride("online");
    return true;
  }
  if (cleaned.includes("force degraded") || cleaned === "degraded mode") {
    if (onDemoOverride) onDemoOverride("degraded");
    return true;
  }

  // 3. Fallback for "open <term>" not in known list -> Google search in new tab
  if (isOpenAction && targetQuery.length > 0) {
    const searchUrl = `https://google.com/search?q=${encodeURIComponent(targetQuery)}`;
    console.log(`Fallback search for [${transcript}]: opening ${searchUrl}`);
    window.open(searchUrl, "_blank");
    return true;
  }

  // Return false if transcript is not a command (places text in prompt input for user review)
  return false;
}
