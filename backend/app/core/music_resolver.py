"""
Sentinel AI — Fuzzy Music Query Resolver
=========================================
Extracts song titles and artist names from natural language transcripts,
ranks candidate tracks using token similarity, title, and artist similarity,
and selects the best track to play on Spotify.
"""

import difflib
import logging
import re
from typing import Dict, Optional, Tuple

logger = logging.getLogger("sentinel.music_resolver")


class MusicResolver:
    """Fuzzy music query extractor and track ranking engine."""

    def extract_song_and_artist(self, prompt: str) -> Tuple[str, Optional[str]]:
        """
        Extracts (song_name, artist_name) from natural prompt.
        Examples:
          "Arijit Singh ka Kesariya chalao" -> song="Kesariya", artist="Arijit Singh"
          "play Kesariya by Imagine Dragons" -> song="Kesariya", artist="Imagine Dragons"
          "kesariya song" -> song="Kesariya", artist=None
        """
        text = prompt.strip()
        clean_text = re.sub(r"\s+(?:chalao|chala|bajao|baja|play\s+karo|play|song|gana|music|track)$", "", text, flags=re.IGNORECASE).strip()

        # Pattern: "<artist> ka/ke/ki <song>"
        ka_match = re.search(r"^(.+?)\s+(?:ka|ke|ki)\s+(.+)$", clean_text, re.IGNORECASE)
        if ka_match:
            artist = ka_match.group(1).strip()
            song = ka_match.group(2).strip()
            song = re.sub(r"\s+(?:song|gana|music|track)$", "", song, flags=re.IGNORECASE).strip()
            return song, artist

        # Pattern: "<song> by <artist>"
        by_match = re.search(r"^(.+?)\s+by\s+(.+)$", text, re.IGNORECASE)
        if by_match:
            song = by_match.group(1).strip()
            artist = by_match.group(2).strip()
            song = re.sub(r"^(?:play|start|chalao)\s+", "", song, flags=re.IGNORECASE).strip()
            return song, artist

        # Standard song query: strip leading "play", trailing "song/gana"
        song = re.sub(r"^(?:play|chalao|bajao|start|play\s+karo)\s+", "", text, flags=re.IGNORECASE).strip()
        song = re.sub(r"\s+(?:song|gana|music|track|from\s+movie)$", "", song, flags=re.IGNORECASE).strip()

        return song, None

    def rank_candidate(self, query_song: str, query_artist: Optional[str], candidate_title: str, candidate_artist: str) -> float:
        """
        Calculates a 0.0 - 1.0 similarity score between query and candidate.
        Ranks title similarity, artist similarity, and token set overlap.
        """
        title_score = difflib.SequenceMatcher(None, query_song.lower(), candidate_title.lower()).ratio()

        artist_score = 1.0
        if query_artist and candidate_artist:
            artist_score = difflib.SequenceMatcher(None, query_artist.lower(), candidate_artist.lower()).ratio()

        # Token set ratio check
        query_words = set(re.findall(r"\w+", query_song.lower()))
        candidate_words = set(re.findall(r"\w+", candidate_title.lower()))
        token_overlap = len(query_words & candidate_words) / max(1, len(query_words))

        weighted_score = (title_score * 0.5) + (token_overlap * 0.3) + (artist_score * 0.2)
        return min(1.0, weighted_score)

    def resolve(self, prompt: str) -> Tuple[str, Optional[str], str, float]:
        """
        Resolves prompt into (song_name, artist_name, search_query, confidence_score).
        """
        song, artist = self.extract_song_and_artist(prompt)
        query = f"{song} {artist}".strip() if artist else song

        # Confidence heuristic
        confidence = 0.95 if song else 0.5

        logger.info(f"[MUSIC] query='{query}' song='{song}' artist='{artist}' confidence={confidence:.2f}")
        return song, artist, query, confidence


# Single shared instance
music_resolver = MusicResolver()
