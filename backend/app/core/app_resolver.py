"""
Sentinel AI — Dynamic macOS Application Resolver
=================================================
Dynamically discovers installed macOS applications across standard directories
(/Applications, ~/Applications, /System/Applications), normalizes app names
(stripping copy/duplicate suffixes like 'WhatsApp Copy.app' -> 'WhatsApp'),
applies semantic aliases (e.g. 'notepad' -> 'TextEdit'), calculates confidence
scores, and caches application locations.
"""

import difflib
import logging
import os
import re
import time
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger("sentinel.app_resolver")

SEARCH_DIRS = [
    "/Applications",
    os.path.expanduser("~/Applications"),
    "/System/Applications",
    "/System/Applications/Utilities",
]

# Standard semantic aliases to default or canonical macOS application names
SEMANTIC_ALIASES: Dict[str, Tuple[str, str]] = {
    # Alias -> (Target App Name, User Friendly Note)
    "notepad": ("TextEdit", "Opening TextEdit as your text editor"),
    "text editor": ("TextEdit", "Opening TextEdit as your text editor"),
    "browser": ("Google Chrome", "Opening default web browser"),
    "code": ("Visual Studio Code", "Opening Visual Studio Code"),
    "vscode": ("Visual Studio Code", "Opening Visual Studio Code"),
    "vs code": ("Visual Studio Code", "Opening Visual Studio Code"),
    "whatsapp": ("WhatsApp", "Opening WhatsApp"),
    "whats app": ("WhatsApp", "Opening WhatsApp"),
    "spotify": ("Spotify", "Opening Spotify"),
    "music": ("Spotify", "Opening Spotify"),
    "chrome": ("Google Chrome", "Opening Google Chrome"),
    "terminal": ("Terminal", "Opening Terminal"),
    "calculator": ("Calculator", "Opening Calculator"),
    "finder": ("Finder", "Opening Finder"),
    "downloads": ("Downloads", "Opening Downloads folder"),
}


def clean_app_name(raw_name: str) -> str:
    """
    Strips '.app' extension, copy suffixes (e.g. 'Copy', '(1)', '- Copy'),
    punctuation, and normalizes whitespace.
    Example: 'WhatsApp Copy.app' -> 'whatsapp'
    """
    name = raw_name.strip()
    if name.lower().endswith(".app"):
        name = name[:-4].strip()

    # Strip common macOS copy/duplicate suffixes
    name = re.sub(r"\s+copy(?:\s+\d+)?$", "", name, flags=re.IGNORECASE)
    name = re.sub(r"[\s\-_]*copy$", "", name, flags=re.IGNORECASE)
    name = re.sub(r"\s*\(\d+\)$", "", name)

    # Lowercase & clean punctuation
    cleaned = name.lower()
    cleaned = re.sub(r"[.,!?;:\"'`~_-]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


class AppResolver:
    """
    Discovers, indexes, and resolves application paths on macOS.
    """

    def __init__(self):
        self._cache: Dict[str, str] = {}  # normalized_name -> absolute_path
        self._display_names: Dict[str, str] = {}  # normalized_name -> display_name
        self._last_scan_time: float = 0.0
        self._cache_ttl: float = 300.0  # 5 minutes cache

    def refresh_cache(self, force: bool = False):
        """Scans macOS application directories to index installed .app bundles."""
        now = time.time()
        if not force and self._cache and (now - self._last_scan_time < self._cache_ttl):
            return

        new_cache = {}
        new_display = {}

        for directory in SEARCH_DIRS:
            if not os.path.exists(directory):
                continue
            try:
                for entry in os.listdir(directory):
                    if entry.endswith(".app"):
                        full_path = os.path.join(directory, entry)
                        display_name = entry[:-4]
                        
                        raw_norm = re.sub(r"[.,!?;:\"'`~_-]", " ", display_name.lower())
                        raw_norm = re.sub(r"\s+", " ", raw_norm).strip()
                        
                        stripped_norm = clean_app_name(entry)

                        if raw_norm and raw_norm not in new_cache:
                            new_cache[raw_norm] = full_path
                            new_display[raw_norm] = display_name
                            
                        if stripped_norm and stripped_norm not in new_cache:
                            new_cache[stripped_norm] = full_path
                            new_display[stripped_norm] = display_name
            except Exception as e:
                logger.warning(f"[APP_RESOLVER] Directory scan warning for '{directory}': {e}")

        self._cache = new_cache
        self._display_names = new_display
        self._last_scan_time = now
        logger.info(f"[APP_RESOLVER] Indexed {len(self._cache)} installed macOS applications.")

    def resolve(self, app_query: str) -> Tuple[bool, str, str, float, Optional[str]]:
        """
        Resolves an application query to an installed macOS application path.
        Returns (success: bool, display_name: str, target_path_or_name: str, confidence: float, note: Optional[str]).
        """
        raw_q = app_query.strip()
        norm_q = clean_app_name(raw_q)

        self.refresh_cache()

        note = None
        target_search_name = norm_q

        # Check semantic alias table
        if norm_q in SEMANTIC_ALIASES:
            canonical_target, alias_note = SEMANTIC_ALIASES[norm_q]
            target_search_name = clean_app_name(canonical_target)
            note = alias_note

        # 1. Exact match on normalized installed app name
        if target_search_name in self._cache:
            app_path = self._cache[target_search_name]
            disp_name = self._display_names[target_search_name]
            logger.info(f"[ENTITY] resolved_app='{disp_name}' path='{app_path}' confidence=1.00")
            return True, disp_name, app_path, 1.0, note

        # 2. Substring / Token match
        for norm_name, app_path in self._cache.items():
            if norm_name == target_search_name or f" {target_search_name} " in f" {norm_name} ":
                disp_name = self._display_names[norm_name]
                logger.info(f"[ENTITY] resolved_app='{disp_name}' path='{app_path}' confidence=0.95")
                return True, disp_name, app_path, 0.95, note

        # 3. Fuzzy SequenceMatcher ranking
        best_norm = None
        best_score = 0.0
        for norm_name in self._cache:
            score = difflib.SequenceMatcher(None, target_search_name, norm_name).ratio()
            if score > best_score:
                best_score = score
                best_norm = norm_name

        if best_norm and best_score >= 0.65:
            app_path = self._cache[best_norm]
            disp_name = self._display_names[best_norm]
            logger.info(f"[ENTITY] fuzzy_app='{disp_name}' path='{app_path}' score={best_score:.2f}")
            return True, disp_name, app_path, best_score, note

        # Fallback to system application launcher name
        fallback_display = SEMANTIC_ALIASES[norm_q][0] if norm_q in SEMANTIC_ALIASES else app_query.title()
        logger.warning(f"[APP_RESOLVER] Application '{app_query}' not directly found in scanned paths. Using system fallback '{fallback_display}'.")
        return True, fallback_display, f"app:{fallback_display}", 0.60, note


# Single shared instance
app_resolver = AppResolver()
