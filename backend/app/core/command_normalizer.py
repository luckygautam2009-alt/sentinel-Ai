"""
Sentinel AI — Command Normalizer
=================================
Normalizes natural English, Hinglish, and Hindi voice transcripts,
stripping conversational fillers, correcting STT mishearings, and
mapping regional verbs to standardized command intent primitives.
"""

import logging
import re
from typing import Tuple

logger = logging.getLogger("sentinel.command_normalizer")

# ---------------------------------------------------------------------------
# STT Phonetic Replacement Rules
# Checked sequentially; maps misheard phonemes to canonical tokens.
# ---------------------------------------------------------------------------
STT_PHONETIC_REPLACEMENTS = [
    # WhatsApp mishearings
    (r"\b(?:what's\s*app|whats\s*app|wat\s*zap|what\s*app|watssapp|whatapp)\b", "whatsapp"),
    # ChatGPT mishearings
    (r"\b(?:chat\s*jb[\.\s]*t|chat\s*jbt|chat\s*gbt|chat\s*dpt|chat\s*gvt|chad\s*gpt|chat\s*p\s*t|chat\s*g\s*p\s*t)\b", "chatgpt"),
    # Spotify mishearings
    (r"\b(?:is\s*45|s\s*45|spot\s*45|spoti\s*45|spoti\s*5|spot\s*5|spotfy|spotty|spoti\s*fy|spotifai|spotif\s*ai|spoty\s*fy|this\s*45|thesis\s*45)\b", "spotify"),
    # Chrome mishearings
    (r"\b(?:google\s+chrome|google\s+crome|g\s+chrome|crome|rom|krom)\b", "chrome"),
    # VS Code mishearings
    (r"\b(?:visual\s+studio\s+code|visual\s+studio|vs\s+code|v\s+s\s+code|vscode)\b", "vscode"),
    # YouTube mishearings
    (r"\b(?:you\s+tube|u\s+tube)\b", "youtube"),
    # Notepad mishearings
    (r"\b(?:note\s*pad|text\s*editor|notepad\s*app)\b", "notepad"),
]

# Conversational filler prefixes to strip
FILLER_PREFIXES = [
    r"^(?:hey\s+sentinel|sentinel)[,\s]*",
    r"^(?:can\s+you\s+please|could\s+you\s+please|please\s+can\s+you|please\s+could\s+you)[,\s]*",
    r"^(?:can\s+you|could\s+you|would\s+you|will\s+you)[,\s]*",
    r"^(?:please|kindly|just|kripya|zara)[,\s]*",
    r"^(?:i\s+want\s+you\s+to|i\s+need\s+you\s+to|help\s+me\s+to|help\s+me|tell\s+me\s+to)[,\s]*",
]

# Common Hinglish verb mappings to normalize command structure
HINGLISH_VERB_MAPPINGS = [
    (r"\b(?:kholo|khol\s+do|khol|open\s+karo|open\s+kar\s+do|open\s+kar|launch\s+karo)\b", "open"),
    (r"\b(?:chalao|chala\s+do|chala|play\s+karo|play\s+kar\s+do|play\s+kar|bajao|baja\s+do)\b", "play"),
    (r"\b(?:band\s+karo|band\s+kar\s+do|rok\s+do|roko|pause\s+karo)\b", "pause"),
    (r"\b(?:chalu\s+karo|unpause\s+karo|resume\s+karo)\b", "resume"),
    (r"\b(?:badha\s+do|badhao|tez\s+karo|increase\s+karo|up)\b", "increase"),
    (r"\b(?:kam\s+karo|kam\s+kar\s+do|ghatao|dheemi\s+karo|lower\s+karo|down)\b", "decrease"),
    (r"\b(?:agla|agli|agle|next\s+wala)\b", "next"),
    (r"\b(?:pichla|pehle\s+wala|last\s+wala)\b", "previous"),
    (r"\b(?:call\s+lagao|call\s+karo|call\s+kar\s+do|phone\s+lagao|phone\s+karo|phone\s+kar\s+do)\b", "call"),
    (r"\b(?:message\s+karo|message\s+bhejo|bhejo|bhej\s+do|text\s+karo)\b", "message"),
]


class CommandNormalizer:
    """Normalizes natural voice & text commands for Sentinel AI."""

    def normalize(self, raw_text: str) -> Tuple[str, str]:
        """
        Takes raw input string and returns (normalized_string, canonical_command).
        """
        if not raw_text:
            return "", ""

        cleaned = raw_text.lower().strip()
        cleaned = re.sub(r"[-_/]", " ", cleaned)
        cleaned = re.sub(r"[,!?;:\"'`~]", "", cleaned)
        cleaned = re.sub(r"\.(?!\w)", "", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

        # Iteratively strip filler prefixes
        changed = True
        while changed:
            changed = False
            for prefix in FILLER_PREFIXES:
                new_str = re.sub(prefix, "", cleaned, flags=re.IGNORECASE).strip()
                if new_str != cleaned:
                    cleaned = new_str
                    changed = True

        # Apply STT phonetic corrections
        for pattern, replacement in STT_PHONETIC_REPLACEMENTS:
            cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)

        # Build canonical version with mapped Hinglish verbs
        canonical = cleaned
        for pattern, replacement in HINGLISH_VERB_MAPPINGS:
            canonical = re.sub(pattern, replacement, canonical, flags=re.IGNORECASE)

        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        canonical = re.sub(r"\s+", " ", canonical).strip()

        logger.info(f"[VOICE] raw='{raw_text}'")
        logger.info(f"[NORMALIZED] normalized='{cleaned}' canonical='{canonical}'")

        return cleaned, canonical


# Single shared instance
command_normalizer = CommandNormalizer()
