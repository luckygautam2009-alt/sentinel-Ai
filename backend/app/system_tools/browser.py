import logging
import subprocess
from typing import Optional, Tuple
from urllib.parse import urlparse

logger = logging.getLogger("sentinel.system_tools.browser")


def open_website(url: str, browser_app: Optional[str] = None) -> Tuple[bool, str]:
    """
    Safely opens a target URL in default or specified macOS browser.
    Validates URL scheme (http/https only) to prevent arbitrary shell injection.
    Returns (success: bool, message: str).
    """
    url_clean = url.strip()
    if not url_clean.startswith("http://") and not url_clean.startswith("https://"):
        url_clean = f"https://{url_clean}"

    # Validate URL
    try:
        parsed = urlparse(url_clean)
        if parsed.scheme not in ["http", "https"] or not parsed.netloc:
            return False, f"Invalid URL structure '{url}'"
    except Exception as e:
        return False, f"URL parse error: {str(e)}"

    logger.info(f"[ACTION] browser.open_url url='{url_clean}' browser='{browser_app or 'default'}'")

    try:
        if browser_app:
            cmd = ["open", "-a", browser_app, url_clean]
        else:
            cmd = ["open", url_clean]

        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            msg = f"Opened {url_clean}" + (f" in {browser_app}" if browser_app else "")
            logger.info(f"[RESULT] SUCCESS: {msg}")
            return True, msg

        err = res.stderr.strip() or "Failed to open URL"
        logger.error(f"[RESULT] FAILURE: {err}")
        return False, f"Browser launch failed: {err}"
    except Exception as e:
        logger.error(f"[RESULT] FAILURE: {e}")
        return False, f"Browser error: {str(e)}"
