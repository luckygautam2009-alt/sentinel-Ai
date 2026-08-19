"""
Sentinel AI — Intent Engine & Action Planner
=============================================
Deterministic system command router, action planner, and entity resolver.
Integrates command normalization, application discovery, website resolution,
fuzzy music query ranking, and WhatsApp desktop calling/messaging.
Enforces structured logging and safe allowlisted execution.
"""

import difflib
import logging
import re
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from app.core.command_normalizer import command_normalizer
from app.core.app_resolver import app_resolver
from app.core.website_resolver import website_resolver
from app.core.music_resolver import music_resolver
from app.core.entity_resolver import entity_resolver

from app.system_tools.applications import open_application
from app.system_tools.browser import open_website
from app.system_tools.brightness import set_brightness, increase_brightness, decrease_brightness
from app.system_tools.screenshot import take_screenshot
from app.system_tools.spotify import play, pause, next_track, previous_track, search_and_play
from app.system_tools.timer import set_timer
from app.system_tools.volume import mute_volume, set_volume, unmute_volume, increase_volume, decrease_volume
from app.system_tools.whatsapp import send_whatsapp_message, call_whatsapp_contact
from app.system_tools.dictation import dictate_to_application

logger = logging.getLogger("sentinel.intent_engine")


class IntentType(str, Enum):
    ASK_AI = "ASK_AI"
    SET_VOLUME = "SET_VOLUME"
    MUTE = "MUTE"
    UNMUTE = "UNMUTE"
    INCREASE_VOLUME = "INCREASE_VOLUME"
    DECREASE_VOLUME = "DECREASE_VOLUME"
    SET_BRIGHTNESS = "SET_BRIGHTNESS"
    INCREASE_BRIGHTNESS = "INCREASE_BRIGHTNESS"
    DECREASE_BRIGHTNESS = "DECREASE_BRIGHTNESS"
    OPEN_APP = "OPEN_APP"
    OPEN_WEBSITE = "OPEN_WEBSITE"
    TAKE_SCREENSHOT = "TAKE_SCREENSHOT"
    PLAY_MUSIC = "PLAY_MUSIC"
    PAUSE_MUSIC = "PAUSE_MUSIC"
    RESUME_MUSIC = "RESUME_MUSIC"
    SKIP_MUSIC = "SKIP_MUSIC"
    PREVIOUS_MUSIC = "PREVIOUS_MUSIC"
    SET_TIMER = "SET_TIMER"
    WHATSAPP_OPEN = "WHATSAPP_OPEN"
    WHATSAPP_MESSAGE = "WHATSAPP_MESSAGE"
    CALL_CONTACT = "CALL_CONTACT"
    DICTATE_TO_APP = "DICTATE_TO_APP"



def log_structured_intent(
    voice: str,
    normalized: str,
    intent: str,
    entity: str,
    confidence: float,
    action: str,
    result: str,
):
    """
    Standardized 7-line structured logger required for Sentinel AI.
    """
    log_msg = (
        f"\n[VOICE] {voice}\n"
        f"[NORMALIZED] {normalized}\n"
        f"[INTENT] {intent}\n"
        f"[ENTITY] {entity}\n"
        f"[CONFIDENCE] {confidence:.2f}\n"
        f"[ACTION] {action}\n"
        f"[RESULT] {result}"
    )
    logger.info(log_msg)


class IntentEngine:
    """
    Deterministic system command & desktop action planner.
    Performs command normalization, intent identification, entity resolution,
    and safe execution through allowlisted system tool adapters.
    """

    def normalize(self, text: str) -> str:
        """Normalized representation using command normalizer."""
        norm_str, _ = command_normalizer.normalize(text)
        return norm_str

    def parse_and_execute(self, prompt: str) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
        """
        Parses raw prompt and executes deterministic system action(s).
        Returns (is_system_action: bool, result_text: Optional[str], details: Optional[Dict]).
        """
        raw_prompt = prompt.strip()
        if not raw_prompt:
            return False, None, None

        # Short-circuit: prompts containing document or image attachment headers must route to AI Cloud LLM
        if any(tag in raw_prompt for tag in ("DOCUMENT CONTENT:", "[Attached Document:", "IMAGE OCR TEXT:")):
            return False, None, None

        norm_text, canonical = command_normalizer.normalize(raw_prompt)


        # ----------------------------------------------------------------
        # 0. Check for Compound Commands ("open Spotify and play Kesariya", etc.)
        # ----------------------------------------------------------------
        if " and " in norm_text or " aur " in norm_text or " then " in norm_text:
            parts = re.split(r"\s+(?:and|aur|then)\s+", norm_text, maxsplit=1)
            if len(parts) == 2:
                is_a1, msg1, meta1 = self._parse_single_intent(raw_prompt, parts[0].strip(), command_normalizer.normalize(parts[0])[1])
                is_a2, msg2, meta2 = self._parse_single_intent(raw_prompt, parts[1].strip(), command_normalizer.normalize(parts[1])[1])
                if is_a1 or is_a2:
                    combined_msg = f"{msg1 or ''} | {msg2 or ''}".strip(" |")
                    res_tag = "SUCCESS" if (meta1 and meta1.get("success") and meta2 and meta2.get("success")) else "PARTIAL_SUCCESS"
                    log_structured_intent(
                        voice=raw_prompt,
                        normalized=norm_text,
                        intent="COMPOUND_ACTION",
                        entity="multiple",
                        confidence=1.0,
                        action="compound_executor",
                        result=res_tag,
                    )
                    return True, combined_msg, {
                        "intent": meta1.get("intent") if meta1 else (meta2.get("intent") if meta2 else IntentType.OPEN_APP),
                        "success": True,
                        "compound": True,
                        "plan": [meta1, meta2],
                    }

        return self._parse_single_intent(raw_prompt, norm_text, canonical)

    def _parse_single_intent(self, raw_prompt: str, norm_text: str, canonical: Optional[str] = None) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
        """Parses a single normalized command and invokes safe system adapter."""
        target_text = (canonical or norm_text).strip()

        # ----------------------------------------------------------------
        # 1. WhatsApp Call Intent ("call Yash", "Yash ko call lagao", "Yash ko phone karo")
        # ----------------------------------------------------------------
        call_match = re.search(
            r"^(?:call|phone)\s+([a-z0-9\s]+?)(?:\s+(?:on|via)\s+whatsapp)?$",
            target_text,
            re.IGNORECASE,
        )
        if not call_match:
            call_match = re.search(
                r"^([a-z0-9\s]+?)\s+(?:ko|ko\s+whatsapp\s+pe|pe)?\s*(?:whatsapp\s+)?call$",
                target_text,
                re.IGNORECASE,
            )

        if call_match:
            contact_part = call_match.group(1).strip()
            if contact_part and contact_part not in ["me", "music", "app", "spotify", "chrome"]:
                resolved_contact, conf, is_ambiguous = entity_resolver.resolve_contact(contact_part)
                if is_ambiguous:
                    err_msg = f"Multiple contacts match '{contact_part}'. Please clarify which contact to call."
                    log_structured_intent(
                        voice=raw_prompt,
                        normalized=norm_text,
                        intent=IntentType.CALL_CONTACT.value,
                        entity=contact_part,
                        confidence=conf,
                        action="whatsapp.call_contact",
                        result="FAILED (Ambiguous contact)",
                    )
                    return True, err_msg, {
                        "intent": IntentType.CALL_CONTACT,
                        "contact": contact_part,
                        "success": False,
                        "clarification_needed": True,
                    }

                success, msg = call_whatsapp_contact(resolved_contact)
                log_structured_intent(
                    voice=raw_prompt,
                    normalized=norm_text,
                    intent=IntentType.CALL_CONTACT.value,
                    entity=resolved_contact,
                    confidence=conf,
                    action="whatsapp.call_contact",
                    result="SUCCESS" if success else "FAILED",
                )
                return True, msg, {"intent": IntentType.CALL_CONTACT, "contact": resolved_contact, "success": success}

        # ----------------------------------------------------------------
        # 2. Volume Commands
        # ----------------------------------------------------------------
        vol_match = re.search(
            r"(?:set\s+)?(?:volume|audio|awaz|aawaz)\s+(?:to\s+)?(\d{1,3})"
            r"(?:\s*percent|\s*%|\s*pratishat)?(?:\s*kar\s*do|\s*karo|\s*pe\s*set\s*karo)?",
            target_text,
        )
        if not vol_match:
            vol_match = re.search(
                r"^volume\s+(\d{1,3})(?:\s*percent|\s*%|\s*pratishat)?$",
                target_text,
            )
        if vol_match:
            level = int(vol_match.group(1))
            success, msg = set_volume(level)
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.SET_VOLUME.value,
                entity=f"{level}%",
                confidence=1.0,
                action="volume.set",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.SET_VOLUME, "level": level, "success": success}

        if re.search(r"\b(?:mute|silence)\b", target_text):
            success, msg = mute_volume()
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.MUTE.value,
                entity="audio",
                confidence=1.0,
                action="volume.mute",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.MUTE, "success": success}

        if re.search(r"\b(?:unmute|enable\s+sound|sound\s+on)\b", target_text):
            success, msg = unmute_volume()
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.UNMUTE.value,
                entity="audio",
                confidence=1.0,
                action="volume.unmute",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.UNMUTE, "success": success}

        if re.search(r"\b(?:increase|raise|boost|higher|up)\s+volume\b|\bvolume\s+(?:increase|badha|up)\b", target_text):
            success, msg = increase_volume()
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.INCREASE_VOLUME.value,
                entity="volume",
                confidence=1.0,
                action="volume.increase",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.INCREASE_VOLUME, "success": success}

        if re.search(r"\b(?:lower|decrease|reduce|down)\s+volume\b|\bvolume\s+(?:decrease|kam|down)\b", target_text):
            success, msg = decrease_volume()
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.DECREASE_VOLUME.value,
                entity="volume",
                confidence=1.0,
                action="volume.decrease",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.DECREASE_VOLUME, "success": success}

        # ----------------------------------------------------------------
        # 3. Brightness Commands
        # ----------------------------------------------------------------
        bright_match = re.search(
            r"(?:set\s+)?brightness\s+(?:to\s+)?(\d{1,3})(?:\s*percent|\s*%)?",
            target_text,
        )
        if bright_match:
            level = int(bright_match.group(1))
            success, msg = set_brightness(level)
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.SET_BRIGHTNESS.value,
                entity=f"{level}%",
                confidence=1.0,
                action="brightness.set",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.SET_BRIGHTNESS, "level": level, "success": success}

        if re.search(r"\b(?:lower|decrease|dim|reduce)\s+brightness\b|\bbright(?:ness)?\s+(?:decrease|kam|ghat)\b", target_text):
            success, msg = decrease_brightness()
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.DECREASE_BRIGHTNESS.value,
                entity="brightness",
                confidence=1.0,
                action="brightness.decrease",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.DECREASE_BRIGHTNESS, "level": 30, "success": success}

        if re.search(r"\b(?:increase|raise|boost|higher|brighter)\s+brightness\b|\bbright(?:ness)?\s+(?:increase|badha|tez|badh)\b", target_text):
            success, msg = increase_brightness()
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.INCREASE_BRIGHTNESS.value,
                entity="brightness",
                confidence=1.0,
                action="brightness.increase",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.INCREASE_BRIGHTNESS, "level": 80, "success": success}

        # ----------------------------------------------------------------
        # 3.5 Dictation to App ("notepad khol ke likho ...", "open notepad and type ...", "TextEdit me likho ...")
        # ----------------------------------------------------------------
        dictate_match = re.search(
            r"^(?:open|launch)?\s*(notepad|textedit|notes|vscode|code|word)\s+(?:khol\s+ke|open\s+ke|me|in|and)?\s*(?:likho|type|write|say|dictate)\s+(.+)$",
            target_text,
            re.IGNORECASE,
        )
        if not dictate_match:
            dictate_match = re.search(
                r"^(?:type|write|dictate)\s+(.+?)\s+(?:in|into|on|to)\s+(notepad|textedit|notes|vscode|code|word)$",
                target_text,
                re.IGNORECASE,
            )
            if dictate_match:
                app_part = dictate_match.group(2).strip()
                text_part = dictate_match.group(1).strip()
            else:
                app_part, text_part = None, None
        else:
            app_part = dictate_match.group(1).strip()
            text_part = dictate_match.group(2).strip()

        if app_part and text_part:
            success, msg = dictate_to_application(app_part, text_part)
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.DICTATE_TO_APP.value,
                entity=f"App: {app_part}, Text: '{text_part}'",
                confidence=1.0,
                action="dictation.type_into_application",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {
                "intent": IntentType.DICTATE_TO_APP,
                "app": app_part,
                "text": text_part,
                "success": success,
            }

        # ----------------------------------------------------------------
        # 4. WhatsApp Messaging & Dictation ("WhatsApp khol ke Krish ko hello bolo")
        # ----------------------------------------------------------------
        wa_msg_match = re.search(
            r"^(?:send|post)?\s*(?:a\s+)?(?:whatsapp\s+)?message\s+(?:to\s+)?([a-z0-9\s]+?)\s+(?:saying|that|with|\s)\s*(.+)$",
            target_text,
            re.IGNORECASE,
        )
        if not wa_msg_match:
            wa_msg_match = re.search(
                r"^([a-z0-9\s]+?)\s+(?:ko|ko\s+whatsapp\s+pe|pe)?\s*(?:message|text)\s+(.+)$",
                target_text,
                re.IGNORECASE,
            )
        if not wa_msg_match:
            wa_msg_match = re.search(
                r"^(?:whatsapp\s+)?(?:open\s+ke\s+|khol\s+ke\s+)?([a-z0-9\s]+?)\s+ko\s+(?:whatsapp\s+pe\s+)?(.+?)\s+(?:bolo|say|message)$",
                target_text,
                re.IGNORECASE,
            )
        if not wa_msg_match:
            wa_msg_match = re.search(
                r"^(?:open\s+whatsapp\s+and\s+)?say\s+(.+?)\s+to\s+([a-z0-9\s]+?)(?:\s+on\s+whatsapp)?$",
                target_text,
                re.IGNORECASE,
            )
            if wa_msg_match:
                contact_part = wa_msg_match.group(2).strip()
                msg_content = wa_msg_match.group(1).strip()
            else:
                contact_part, msg_content = None, None
        else:
            contact_part = wa_msg_match.group(1).strip()
            msg_content = wa_msg_match.group(2).strip()


        if contact_part and msg_content:
            resolved_contact, conf, is_ambiguous = entity_resolver.resolve_contact(contact_part)
            if is_ambiguous:
                err_msg = f"Multiple contacts match '{contact_part}'. Please clarify which contact to message."
                log_structured_intent(
                    voice=raw_prompt,
                    normalized=norm_text,
                    intent=IntentType.WHATSAPP_MESSAGE.value,
                    entity=contact_part,
                    confidence=conf,
                    action="whatsapp.send_message",
                    result="FAILED (Ambiguous contact)",
                )
                return True, err_msg, {
                    "intent": IntentType.WHATSAPP_MESSAGE,
                    "contact": contact_part,
                    "message": msg_content,
                    "success": False,
                    "clarification_needed": True,
                }

            success, msg = send_whatsapp_message(resolved_contact, msg_content, auto_send=True)
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.WHATSAPP_MESSAGE.value,
                entity=f"{resolved_contact}: '{msg_content}'",
                confidence=conf,
                action="whatsapp.send_message",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {
                "intent": IntentType.WHATSAPP_MESSAGE,
                "contact": resolved_contact,
                "message": msg_content,
                "auto_send": True,
                "success": success,
            }


        # ----------------------------------------------------------------
        # 5. Screenshot
        # ----------------------------------------------------------------
        if re.search(
            r"\b(?:take\s+(?:a\s+)?screenshot|capture\s+(?:the\s+)?screen|screen\s+capture|screenshot\s+(?:lo|le\s+lo|kheecho))\b",
            target_text,
        ):
            success, msg = take_screenshot()
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.TAKE_SCREENSHOT.value,
                entity="screen",
                confidence=1.0,
                action="screenshot.capture",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.TAKE_SCREENSHOT, "success": success}

        # ----------------------------------------------------------------
        # 6. Timer
        # ----------------------------------------------------------------
        timer_match = re.search(
            r"(?:set\s+(?:a\s+)?)?timer\s+(?:for\s+)?(\d+)\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?|minute|second)",
            target_text,
        )
        if timer_match:
            val = int(timer_match.group(1))
            unit = timer_match.group(2)
            seconds = val * (60 if unit.startswith("min") else 3600 if unit.startswith("h") else 1)
            success, msg = set_timer(seconds)
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.SET_TIMER.value,
                entity=f"{seconds}s",
                confidence=1.0,
                action="timer.set",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.SET_TIMER, "seconds": seconds, "success": success}

        # ----------------------------------------------------------------
        # 7. Website Commands ("open youtube", "chrome me github kholo")
        # ----------------------------------------------------------------
        is_web, web_disp, target_url, browser_pref, web_conf = website_resolver.resolve(target_text)
        if is_web and web_conf >= 0.70:
            success, msg = open_website(target_url, browser_app=browser_pref)
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.OPEN_WEBSITE.value,
                entity=f"{web_disp} ({target_url})",
                confidence=web_conf,
                action=f"browser.open_url({browser_pref or 'default'})",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {
                "intent": IntentType.OPEN_WEBSITE,
                "display_name": web_disp,
                "url": target_url,
                "browser": browser_pref,
                "success": success,
            }

        # ----------------------------------------------------------------
        # 8. Spotify / Music Controls
        # ----------------------------------------------------------------
        if re.search(r"\b(?:pause|stop)\s*(?:music|spotify|song|playback)?\b", target_text):
            success, msg = pause()
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.PAUSE_MUSIC.value,
                entity="spotify",
                confidence=1.0,
                action="spotify.pause",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.PAUSE_MUSIC, "success": success}

        if re.search(r"\b(?:previous|prev|last)\s*(?:song|track|music|gana)?\b", target_text):
            success, msg = previous_track()
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.PREVIOUS_MUSIC.value,
                entity="spotify",
                confidence=1.0,
                action="spotify.previous",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.PREVIOUS_MUSIC, "success": success}

        if re.search(r"\b(?:next|skip)\s*(?:song|track|music|gana)?\b", target_text):
            success, msg = next_track()
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.SKIP_MUSIC.value,
                entity="spotify",
                confidence=1.0,
                action="spotify.next",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.SKIP_MUSIC, "success": success}

        if re.search(r"\b(?:resume|unpause|continue)\s*(?:music|spotify|song)?\b", target_text):
            success, msg = play()
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.RESUME_MUSIC.value,
                entity="spotify",
                confidence=1.0,
                action="spotify.play",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {"intent": IntentType.RESUME_MUSIC, "success": success}

        # Play specific song via Fuzzy Music Resolver
        if "play" in target_text or "chalao" in norm_text or "bajao" in norm_text:
            song, artist, query, conf = music_resolver.resolve(raw_prompt)
            if song and song.lower() not in ["music", "spotify", "gana", "song", "app"]:
                success, msg = search_and_play(query)
                formatted_msg = f"Playing '{song.title()}' on Spotify" if success else msg
                log_structured_intent(
                    voice=raw_prompt,
                    normalized=norm_text,
                    intent=IntentType.PLAY_MUSIC.value,
                    entity=f"Song: '{song.title()}'" + (f" Artist: '{artist}'" if artist else ""),
                    confidence=conf,
                    action="spotify.search_and_play",
                    result="SUCCESS" if success else "FAILED",
                )
                return True, formatted_msg, {
                    "intent": IntentType.PLAY_MUSIC,
                    "song": song,
                    "artist": artist,
                    "query": query,
                    "success": success,
                }

        # ----------------------------------------------------------------
        # 9. Application Launching via Dynamic App Resolver
        # ----------------------------------------------------------------
        app_match = re.search(r"^(?:open|launch|start|go\s+to)\s+([a-z0-9\s\-_]+)$", target_text, re.IGNORECASE)
        if not app_match:
            app_match = re.search(r"^([a-z0-9\s\-_]+)\s+(?:kholo|open)\b", target_text, re.IGNORECASE)

        if app_match:
            app_query = app_match.group(1).strip()
            ok_app, disp_name, target, app_conf, note = app_resolver.resolve(app_query)
            if ok_app and app_conf >= 0.50:
                success, msg = open_application(app_query)
                log_structured_intent(
                    voice=raw_prompt,
                    normalized=norm_text,
                    intent=IntentType.OPEN_APP.value,
                    entity=f"{disp_name} ({target})",
                    confidence=app_conf,
                    action="applications.open",
                    result="SUCCESS" if success else "FAILED",
                )
                return True, msg, {
                    "intent": IntentType.OPEN_APP,
                    "app": disp_name,
                    "confidence": app_conf,
                    "success": success,
                }

        # ----------------------------------------------------------------
        # 10. Standalone Application Name
        # ----------------------------------------------------------------
        ok_app, disp_name, target, app_conf, note = app_resolver.resolve(target_text)
        if ok_app and app_conf >= 0.85:
            success, msg = open_application(target_text)
            log_structured_intent(
                voice=raw_prompt,
                normalized=norm_text,
                intent=IntentType.OPEN_APP.value,
                entity=f"{disp_name} ({target})",
                confidence=app_conf,
                action="applications.open",
                result="SUCCESS" if success else "FAILED",
            )
            return True, msg, {
                "intent": IntentType.OPEN_APP,
                "app": disp_name,
                "confidence": app_conf,
                "success": success,
            }

        # Default: Not a system action -> route to Gemini Cloud AI
        return False, None, None


# Single shared instance
intent_engine = IntentEngine()
