"""
Sentinel AI — Spotify macOS Adapter
====================================
All Spotify control goes through AppleScript (osascript).
NO arbitrary shell commands are generated from LLM text.

Safe exported functions:
  open_spotify()            – launch Spotify and wait until it is ready
  play()                    – resume/start playback
  pause()                   – pause playback
  next_track()              – skip to next track
  previous_track()          – go to previous track
  search_and_play(query)    – search Spotify and play the top result
  control_spotify(action, song, artist)  – legacy unified entry-point
"""

import subprocess
import logging
import time
from typing import Tuple, Optional

logger = logging.getLogger("sentinel.system_tools.spotify")

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _run_applescript(script: str, success_msg: str) -> Tuple[bool, str]:
    """Run an AppleScript snippet. Returns (success, message)."""
    try:
        res = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True, text=True
        )
        if res.returncode == 0:
            msg = success_msg or "Spotify command executed"
            logger.info(f"[SYSTEM ACTION] {msg}")
            return True, msg
        err = res.stderr.strip() or "Spotify application unavailable or unauthorized"
        logger.error(f"[SYSTEM ACTION] Spotify AppleScript error: {err}")
        return False, f"Spotify error: {err}"
    except Exception as e:
        logger.error(f"[SYSTEM ACTION] Spotify exception: {e}")
        return False, f"Spotify action failed: {str(e)}"


def _is_spotify_running() -> bool:
    """Check whether Spotify process is running."""
    try:
        res = subprocess.run(
            ["osascript", "-e", 'tell application "System Events" to return (name of processes) contains "Spotify"'],
            capture_output=True, text=True
        )
        return res.returncode == 0 and "true" in res.stdout.strip().lower()
    except Exception:
        return False


def _launch_and_wait(timeout: int = 12) -> Tuple[bool, str]:
    """
    Launch Spotify and wait until it reports a player state (ready).
    Returns (success, message).
    """
    if not _is_spotify_running():
        logger.info("[SPOTIFY] Launching Spotify...")
        try:
            subprocess.run(["open", "-a", "Spotify"], capture_output=True, text=True)
        except Exception as e:
            return False, f"Failed to launch Spotify: {e}"

    # Poll until Spotify AppleScript bridge is responsive (player state accessible)
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            res = subprocess.run(
                ["osascript", "-e", 'tell application "Spotify" to get player state'],
                capture_output=True, text=True, timeout=3
            )
            if res.returncode == 0 and res.stdout.strip():
                logger.info(f"[SPOTIFY] Ready — player state: {res.stdout.strip()}")
                return True, "Spotify is ready"
        except Exception:
            pass
        time.sleep(0.8)

    return False, "Spotify did not become ready in time"


# ---------------------------------------------------------------------------
# Public safe functions
# ---------------------------------------------------------------------------

def open_spotify() -> Tuple[bool, str]:
    """Launch Spotify (if not running) and wait until it is ready."""
    ok, msg = _launch_and_wait()
    if not ok:
        return False, msg
    return True, "Spotify opened"


def play() -> Tuple[bool, str]:
    """
    Resume/start Spotify playback.
    Launches Spotify first if it isn't running.
    If Spotify has nothing queued (no track selected), starts a fallback playlist.
    """
    ok, msg = _launch_and_wait()
    if not ok:
        return False, msg

    # Check current player state
    state_res = subprocess.run(
        ["osascript", "-e", 'tell application "Spotify" to get player state'],
        capture_output=True, text=True
    )
    current_state = state_res.stdout.strip().lower()
    logger.info(f"[SPOTIFY] Current player state before play: '{current_state}'")

    # Try resume first
    ok, msg = _run_applescript('tell application "Spotify" to play', "Started Spotify playback")
    if ok:
        # Give it a moment then check if actually playing
        time.sleep(1.0)
        check = subprocess.run(
            ["osascript", "-e", 'tell application "Spotify" to get player state'],
            capture_output=True, text=True
        )
        new_state = check.stdout.strip().lower()
        logger.info(f"[SPOTIFY] Player state after play command: '{new_state}'")

        if "playing" in new_state:
            return True, "Spotify playback started"

        # Nothing was queued — start a known Spotify fallback context (Top 50 Global)
        logger.info("[SPOTIFY] No track queued, starting fallback playlist...")
        fallback_ok, fallback_msg = _run_applescript(
            'tell application "Spotify" to play track "spotify:playlist:37i9dQZEVXbMDoHDwVN2tF"',
            "Started Spotify Top 50 playlist"
        )
        if fallback_ok:
            return True, "Opened Spotify and started playing music"
        return True, "Spotify opened (may need a song/playlist selected to start playback)"

    return False, msg


def pause() -> Tuple[bool, str]:
    """Pause Spotify playback."""
    return _run_applescript('tell application "Spotify" to pause', "Spotify paused")


def next_track() -> Tuple[bool, str]:
    """Skip to next track on Spotify."""
    # Launch if needed but don't wait long — next track should work if already running
    if not _is_spotify_running():
        return False, "Spotify is not running. Start Spotify first."
    return _run_applescript('tell application "Spotify" to next track', "Skipped to next track")


def previous_track() -> Tuple[bool, str]:
    """Go to previous track on Spotify."""
    if not _is_spotify_running():
        return False, "Spotify is not running. Start Spotify first."
    return _run_applescript('tell application "Spotify" to previous track', "Went to previous track")


def search_and_play(query: str) -> Tuple[bool, str]:
    """
    Search Spotify for `query` and play the top result.

    Strategy:
      1. Launch Spotify if needed and wait until ready.
      2. Use 'play track' with spotify:search URI to load search results.
      3. Then issue a play command so playback actually starts.

    This approach uses AppleScript to open the search URI directly inside
    Spotify and then starts playback, which is the most reliable macOS method
    without requiring the Spotify Web API.
    """
    if not query or not query.strip():
        return False, "No search query provided"

    ok, msg = _launch_and_wait()
    if not ok:
        return False, msg

    clean_query = query.strip()
    # Encode spaces for URI
    encoded = clean_query.replace(" ", "%20").replace("&", "%26").replace("'", "")
    spotify_search_uri = f"spotify:search:{encoded}"

    logger.info(f"[SPOTIFY] search_and_play query='{clean_query}' uri='{spotify_search_uri}'")

    # Open the search URI — this loads search results in Spotify
    open_res = subprocess.run(["open", spotify_search_uri], capture_output=True, text=True)
    if open_res.returncode != 0:
        err = open_res.stderr.strip() or "Could not open Spotify URI"
        return False, f"Failed to search Spotify for '{clean_query}': {err}"

    # Wait for Spotify to process the URI and populate results
    time.sleep(2.5)

    # Use AppleScript to play the first search result via the URI
    # This triggers playback of the best match in Spotify's search
    script = f'''
tell application "Spotify"
    play track "{spotify_search_uri}"
end tell
'''
    ok, msg = _run_applescript(script, f"Playing '{clean_query}' on Spotify")
    if ok:
        return True, f"Playing '{clean_query}' on Spotify"

    # Fallback: the search URI opened — try plain play in case track loaded
    logger.info("[SPOTIFY] play track URI failed, trying plain play as fallback")
    fallback_ok, fallback_msg = _run_applescript(
        'tell application "Spotify" to play',
        f"Playing '{clean_query}' on Spotify"
    )
    if fallback_ok:
        return True, f"Playing '{clean_query}' on Spotify"

    return False, f"Opened Spotify search for '{clean_query}' but could not auto-start playback. Try clicking Play in Spotify."


# ---------------------------------------------------------------------------
# Legacy unified entry-point (used by existing intent_engine calls)
# ---------------------------------------------------------------------------

def control_spotify(action: str, song: Optional[str] = None, artist: Optional[str] = None) -> Tuple[bool, str]:
    """
    Unified dispatcher. Maps action strings to safe public functions above.
    Actions: 'play', 'pause', 'resume', 'play_resume', 'skip', 'next',
             'previous', 'prev', 'play_song', 'open_and_play'.
    """
    action_clean = action.lower().strip()

    if action_clean in ("pause", "stop"):
        return pause()

    if action_clean in ("resume", "play_resume"):
        return play()

    if action_clean in ("skip", "next"):
        return next_track()

    if action_clean in ("previous", "prev", "back"):
        return previous_track()

    if action_clean in ("open", "open_and_play", "launch"):
        # Just open spotify, then play
        ok, msg = open_spotify()
        if not ok:
            return False, msg
        return play()

    if action_clean == "play":
        if song:
            query = f"{song} {artist}".strip() if artist else song
            return search_and_play(query)
        else:
            return play()

    if action_clean == "play_song" and song:
        query = f"{song} {artist}".strip() if artist else song
        return search_and_play(query)

    return False, f"Unsupported Spotify action '{action}'"
