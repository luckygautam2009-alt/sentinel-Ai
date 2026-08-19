"""
Sentinel AI — Website & Browser Resolver
=========================================
Resolves natural-language website opening commands, domain names,
and specific browser preferences (e.g. "Chrome me YouTube kholo").
"""

import logging
import re
from typing import Optional, Tuple

logger = logging.getLogger("sentinel.website_resolver")

KNOWN_WEBSITE_ALIASES = {
    "youtube": ("YouTube", "https://youtube.com"),
    "github": ("GitHub", "https://github.com"),
    "google": ("Google", "https://google.com"),
    "linkedin": ("LinkedIn", "https://linkedin.com"),
    "instagram": ("Instagram", "https://instagram.com"),
    "chatgpt": ("ChatGPT", "https://chatgpt.com"),
    "spotify web": ("Spotify Web", "https://open.spotify.com"),
    "reddit": ("Reddit", "https://reddit.com"),
    "stackoverflow": ("StackOverflow", "https://stackoverflow.com"),
    "wikipedia": ("Wikipedia", "https://wikipedia.org"),
    "twitter": ("X (Twitter)", "https://x.com"),
    "x": ("X (Twitter)", "https://x.com"),
    "gmail": ("Gmail", "https://mail.google.com"),
    "claude": ("Claude", "https://claude.ai"),
}

# Regex to detect domain names or full URLs
DOMAIN_REGEX = r"\b(?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/[^\s]*)?\b"


class WebsiteResolver:
    """Resolves web destination URLs and browser preferences from natural language."""

    def resolve(self, prompt: str) -> Tuple[bool, Optional[str], Optional[str], Optional[str], float]:
        """
        Parses text for website intents.
        Returns (is_website: bool, display_name: str, target_url: str, browser_app: Optional[str], confidence: float).
        """
        text = prompt.strip().lower()

        # Check for explicit browser preference (e.g., "chrome me youtube kholo", "safari me github kholo")
        browser_app = None
        if "chrome" in text:
            browser_app = "Google Chrome"
        elif "safari" in text:
            browser_app = "Safari"
        elif "firefox" in text:
            browser_app = "Firefox"

        # Check if direct URL exists (e.g. "open wikipedia.org" or "open https://example.com")
        domain_match = re.search(DOMAIN_REGEX, text)
        if domain_match:
            raw_url = domain_match.group(0)
            target_url = raw_url if raw_url.startswith("http") else f"https://{raw_url}"
            display_name = raw_url.replace("https://", "").replace("http://", "").split("/")[0]
            logger.info(f"[ENTITY] resolved_website='{display_name}' url='{target_url}' browser='{browser_app}' confidence=0.99")
            return True, display_name.title(), target_url, browser_app, 0.99

        # Check known website aliases
        for alias, (disp_name, url) in KNOWN_WEBSITE_ALIASES.items():
            if f" {alias} " in f" {text} " or text.startswith(f"{alias} ") or text.endswith(f" {alias}") or text == alias:
                logger.info(f"[ENTITY] resolved_website='{disp_name}' url='{url}' browser='{browser_app}' confidence=0.95")
                return True, disp_name, url, browser_app, 0.95

        return False, None, None, None, 0.0


# Single shared instance
website_resolver = WebsiteResolver()
