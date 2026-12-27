"""Fetch recipe captions from Instagram posts."""

import re
from typing import Optional

import instaloader
import requests

from ..utils import get_logger

logger = get_logger("fetchers.instagram")

_FALLBACK = (
    "Without Instagram access you can still:\n"
    "  - Open the post in your browser, copy the caption, and pass it to\n"
    "    get_recipe_from_caption(caption, url=post_url)\n"
    "  - Use the recipe's own website, if the post links to one\n"
    "See INSTAGRAM_BLOCKING.md for details."
)
_WAIT = "Wait before trying again (at least 15 minutes); repeated attempts can extend the block."
_LOGIN = "Log in with your own account: --username <user> --password <pass>"

# Reason and next step for each HTTP status Instagram refuses with.
_BLOCKED_STATUS = {
    "401": ("Instagram blocked the request (401 Unauthorized).", _WAIT),
    "403": ("Instagram refused the request (403 Forbidden).", _WAIT),
    "429": ("Instagram rate-limited the request (429 Too Many Requests).", _WAIT),
}


class InstagramBlockedError(ValueError):
    """
    Instagram refused the request: rate limit, block, login wall or security check.

    The post itself may be fine. The message says what happened and what to do instead.
    """

    def __init__(self, reason: str, next_step: str):
        super().__init__(f"{reason}\n{next_step}\n\n{_FALLBACK}")
        self.reason = reason


def _find_blocked_status(exc: Exception, shortcode: str = "") -> Optional[str]:
    """Return "401", "403" or "429" if instaloader's error reports that status."""
    if isinstance(exc, instaloader.exceptions.TooManyRequestsException):
        return "429"
    # The error text can contain the URL, and a shortcode can contain "401".
    text = re.sub(r"https?://\S+", "", str(exc))
    if shortcode:
        text = text.replace(shortcode, "")
    match = re.search(r"\b(401|403|429)\b", text)
    return match.group(1) if match else None


def _login(loader: instaloader.Instaloader, username: str, password: str) -> None:
    """Log in, turning each way Instagram can refuse into a clear message."""
    logger.debug(f"Logging in as {username}...")
    try:
        loader.login(username, password)
    except instaloader.exceptions.BadCredentialsException as exc:
        raise ValueError(f"Invalid Instagram credentials for user {username}") from exc
    except instaloader.exceptions.TwoFactorAuthRequiredException as exc:
        raise InstagramBlockedError(
            f"Instagram asked for a two-factor code for {username}.",
            "recipe_scraper can't enter two-factor codes, so this account can't be used here.",
        ) from exc
    except requests.exceptions.RequestException as exc:
        raise ValueError(f"Could not reach Instagram to log in: {exc}") from exc
    except KeyError as exc:
        # instaloader reads the csrftoken cookie, which Instagram leaves out when it blocks us.
        raise InstagramBlockedError("Instagram blocked the login page.", _WAIT) from exc
    except instaloader.exceptions.InstaloaderException as exc:
        if "checkpoint" in str(exc).lower():
            raise InstagramBlockedError(
                f"Instagram wants a security check for {username}.",
                "Log in to Instagram in your browser, complete the check, then try again.",
            ) from exc
        status = _find_blocked_status(exc)
        if status:
            raise InstagramBlockedError(*_BLOCKED_STATUS[status]) from exc
        raise ValueError(f"Failed to log in to Instagram: {exc}") from exc


def fetch_instagram_caption(post_url: str, username: str = None, password: str = None) -> str:
    """
    Fetch the caption of an Instagram post via instaloader.

    ⚠️  NOTE: Instagram actively blocks scraping. Only one attempt is made: retrying
    while blocked makes the block last longer. Catch InstagramBlockedError and fall back
    to get_recipe_from_caption() with a caption you copied yourself.

    Parameters
    ----------
    post_url : str
        Full URL, e.g. "https://www.instagram.com/p/ABC123/"
    username : str, optional
        Instagram username. STRONGLY RECOMMENDED to avoid rate-limiting.
        Required for private posts.
    password : str, optional
        Only used if username is also provided.

    Returns
    -------
    str
        The raw caption text.

    Raises
    ------
    ValueError
        If no shortcode is found in the URL, the post doesn't exist or has no caption,
        the credentials are wrong, or Instagram can't be reached.
    InstagramBlockedError
        If Instagram refuses the request (rate-limited, blocked, login required, etc.).
        A ValueError subclass. Common when fetching without login credentials.
    """
    match = re.search(r"/p/([A-Za-z0-9_-]+)", post_url)
    if not match:
        raise ValueError(
            f"No Instagram shortcode found in URL: {post_url}\n"
            "Expected: https://www.instagram.com/p/SHORTCODE/"
        )
    shortcode = match.group(1)

    logger.debug(f"Fetching Instagram post: {shortcode}")

    if username and not password:
        logger.warning("Instagram username given without a password, so not logging in.")
    if not (username and password):
        logger.warning(
            "No Instagram credentials provided. Instagram may block this request. "
            "Use --username and --password to improve reliability."
        )

    loader = instaloader.Instaloader(
        download_pictures=False,
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        # instaloader would otherwise retry, sleeping for minutes after a 429.
        max_connection_attempts=1,
    )

    logged_in = bool(username and password)
    if logged_in:
        _login(loader, username, password)

    try:
        caption = instaloader.Post.from_shortcode(loader.context, shortcode).caption
    except instaloader.exceptions.QueryReturnedNotFoundException as exc:
        raise ValueError(
            f"Instagram post not found: {shortcode}\n"
            "The post may be deleted, private, or the URL may be incorrect."
        ) from exc
    except instaloader.exceptions.LoginRequiredException as exc:
        raise InstagramBlockedError(
            f"Instagram only shows post {shortcode} to logged-in users.",
            _WAIT if logged_in else _LOGIN,
        ) from exc
    except instaloader.exceptions.AbortDownloadException as exc:
        raise InstagramBlockedError(
            "Instagram stopped the request and wants a login or security check.",
            "Log in to Instagram in your browser, complete any check, then wait before retrying.",
        ) from exc
    except instaloader.exceptions.BadResponseException as exc:
        raise InstagramBlockedError(
            f"Instagram answered without the data for post {shortcode}. "
            "It often does this when it blocks automated requests.",
            _WAIT if logged_in else f"{_WAIT}\n{_LOGIN}",
        ) from exc
    except instaloader.exceptions.InstaloaderException as exc:
        status = _find_blocked_status(exc, shortcode)
        if status:
            reason, next_step = _BLOCKED_STATUS[status]
            if not logged_in:
                next_step += f"\n{_LOGIN}"
            raise InstagramBlockedError(reason, next_step) from exc
        raise ValueError(f"Instagram connection error: {exc}\nTry again later.") from exc
    except Exception as exc:
        raise ValueError(f"Error fetching Instagram post: {exc}") from exc

    if not caption:
        raise ValueError(f"Post {shortcode} has no caption text.")

    logger.info(f"Fetched Instagram post: {shortcode} ({len(caption)} chars)")
    return caption
