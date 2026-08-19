"""
Sentinel AI — Entity Resolver
==============================
Resolves entity parameters such as WhatsApp contact names, verifying
confidence scores and flagging ambiguous entity references.
"""

import difflib
import logging
from typing import List, Optional, Tuple

logger = logging.getLogger("sentinel.entity_resolver")

# Example indexed contacts directory (can be dynamically extended from macOS AddressBook)
DEFAULT_CONTACTS = [
    "Yash Gautam",
    "Yash",
    "Rahul Sharma",
    "Priya Singh",
    "Alex Smith",
]


class EntityResolver:
    """Resolves contact entities and system target parameters."""

    def resolve_contact(self, contact_query: str, known_contacts: Optional[List[str]] = None) -> Tuple[str, float, bool]:
        """
        Resolves a contact query.
        Returns (resolved_contact_name, confidence_score, is_ambiguous).
        """
        clean_q = contact_query.strip().lower()
        contacts = known_contacts or DEFAULT_CONTACTS

        if not clean_q:
            return "", 0.0, False

        # 1. Exact match
        for c in contacts:
            if c.lower() == clean_q:
                logger.info(f"[ENTITY] resolved_contact='{c}' confidence=1.00")
                return c, 1.0, False

        # 2. First-name / Substring match
        matches = [c for c in contacts if clean_q in c.lower() or c.lower().startswith(clean_q)]
        if len(matches) == 1:
            resolved = matches[0]
            logger.info(f"[ENTITY] resolved_contact='{resolved}' confidence=0.95")
            return resolved, 0.95, False
        elif len(matches) > 1:
            logger.warning(f"[ENTITY] Ambiguous contact query '{contact_query}' matches {matches}")
            return matches[0], 0.60, True

        # 3. Fuzzy matching
        best_c = None
        best_score = 0.0
        for c in contacts:
            score = difflib.SequenceMatcher(None, clean_q, c.lower()).ratio()
            if score > best_score:
                best_score = score
                best_c = c

        if best_c and best_score >= 0.65:
            logger.info(f"[ENTITY] fuzzy_contact='{best_c}' score={best_score:.2f}")
            return best_c, best_score, False

        # Fallback to query name directly
        formatted = contact_query.title()
        return formatted, 0.70, False


# Single shared instance
entity_resolver = EntityResolver()
