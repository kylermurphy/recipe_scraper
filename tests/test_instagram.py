"""Offline tests for how Instagram refusals are reported."""

import sys

import instaloader
import pytest
import requests

from recipe_scraper import InstagramBlockedError, cli, get_recipe_from_caption, get_recipe_from_url
from recipe_scraper.fetchers.instagram import fetch_instagram_caption

from .fixtures import SAMPLE_INSTAGRAM_CAPTION

ig = instaloader.exceptions
POST_URL = "https://www.instagram.com/p/ABC123/"


def answer(status, body=b"", headers=None):
    """Build the response Instagram would send."""
    response = requests.Response()
    response.status_code = status
    response.reason = {401: "Unauthorized", 403: "Forbidden", 429: "Too Many Requests"}.get(status)
    response.url = POST_URL
    response._content = body
    response.headers.update(headers or {})
    return response


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    """Skip instaloader's pause before each request."""
    monkeypatch.setattr(instaloader.InstaloaderContext, "do_sleep", lambda self: None)


@pytest.fixture
def instagram(monkeypatch):
    """Make every HTTP request get this answer, and count the requests."""
    calls = []

    def _instagram(response):
        def send(self, method, url, **kwargs):
            calls.append(url)
            return response

        monkeypatch.setattr(requests.Session, "request", send)
        return calls

    return _instagram


@pytest.fixture
def post_error(monkeypatch):
    """Make loading the post raise the given instaloader error."""

    def _post_error(exc):
        def fail(context, shortcode):
            raise exc

        monkeypatch.setattr(instaloader.Post, "from_shortcode", fail)

    return _post_error


@pytest.fixture
def login_error(monkeypatch):
    """Make logging in raise the given error."""

    def _login_error(exc):
        def fail(self, user, password):
            raise exc

        monkeypatch.setattr(instaloader.Instaloader, "login", fail)

    return _login_error


class TestBlockedResponses:
    """Refusals as HTTP answers, through the real instaloader code."""

    @pytest.mark.parametrize(
        "status, reason",
        [(401, "401 Unauthorized"), (403, "403 Forbidden"), (429, "429 Too Many Requests")],
    )
    def test_status(self, instagram, status, reason):
        calls = instagram(answer(status))
        with pytest.raises(InstagramBlockedError) as info:
            fetch_instagram_caption(POST_URL)

        message = str(info.value)
        assert reason in message
        assert "at least 15 minutes" in message
        assert "--username" in message
        assert "get_recipe_from_caption" in message
        assert len(calls) == 1  # never retried

    def test_redirect_to_login(self, instagram):
        location = {"location": "https://www.instagram.com/accounts/login/"}
        instagram(answer(302, headers=location))
        with pytest.raises(InstagramBlockedError, match="logged-in users"):
            fetch_instagram_caption(POST_URL)

    def test_page_without_post_data(self, instagram):
        instagram(answer(200, b"<html><body>Log in</body></html>"))
        with pytest.raises(InstagramBlockedError, match="without the data"):
            fetch_instagram_caption(POST_URL)

    def test_missing_post_is_not_a_block(self, instagram):
        instagram(answer(404))
        with pytest.raises(ValueError, match="post not found") as info:
            fetch_instagram_caption(POST_URL)
        assert not isinstance(info.value, InstagramBlockedError)


class TestPostErrors:
    """Errors instaloader raises while loading the post."""

    def test_checkpoint(self, post_error):
        post_error(ig.AbortDownloadException("400 Bad Request - checkpoint_required"))
        with pytest.raises(InstagramBlockedError, match="security check"):
            fetch_instagram_caption(POST_URL)

    def test_other_connection_error_is_not_a_block(self, post_error):
        post_error(ig.ConnectionException("Connection timed out"))
        with pytest.raises(ValueError, match="timed out") as info:
            fetch_instagram_caption(POST_URL)
        assert not isinstance(info.value, InstagramBlockedError)

    def test_status_digits_in_shortcode_are_ignored(self, post_error):
        url = "https://www.instagram.com/p/A-401-B/"
        post_error(ig.ConnectionException(f"p/A-401-B/: 500 Server Error when accessing {url}"))
        with pytest.raises(ValueError) as info:
            fetch_instagram_caption(url)
        assert not isinstance(info.value, InstagramBlockedError)

    def test_no_caption(self, monkeypatch):
        post = type("Post", (), {"caption": None})()
        monkeypatch.setattr(instaloader.Post, "from_shortcode", lambda context, code: post)
        with pytest.raises(ValueError, match="^Post ABC123 has no caption text"):
            fetch_instagram_caption(POST_URL)

    def test_success(self, monkeypatch):
        post = type("Post", (), {"caption": SAMPLE_INSTAGRAM_CAPTION})()
        monkeypatch.setattr(instaloader.Post, "from_shortcode", lambda context, code: post)
        recipe = get_recipe_from_url(POST_URL)
        assert "banana bread" in recipe.title.lower()
        assert recipe.src_url == POST_URL


class TestLogin:
    """Login failures. None may surface as a raw traceback."""

    @pytest.mark.parametrize(
        "exc, text",
        [
            (ig.TwoFactorAuthRequiredException("2FA"), "two-factor code"),
            (ig.ConnectionException("Login: Checkpoint required."), "security check"),
            (ig.ConnectionException("JSON decode fail, 429 - Too Many Requests."), "rate-limited"),
            (KeyError("csrftoken"), "blocked the login page"),
        ],
    )
    def test_blocked(self, login_error, exc, text):
        login_error(exc)
        with pytest.raises(InstagramBlockedError, match=text):
            fetch_instagram_caption(POST_URL, "someone", "secret")

    @pytest.mark.parametrize(
        "exc, text",
        [
            (ig.BadCredentialsException("wrong"), "Invalid Instagram credentials"),
            (ig.ConnectionException("User someone does not exist."), "does not exist"),
            (requests.exceptions.ConnectionError("no route"), "Could not reach Instagram"),
        ],
    )
    def test_not_a_block(self, login_error, exc, text):
        login_error(exc)
        with pytest.raises(ValueError, match=text) as info:
            fetch_instagram_caption(POST_URL, "someone", "secret")
        assert not isinstance(info.value, InstagramBlockedError)

    def test_username_without_password_warns(self, instagram, caplog):
        instagram(answer(401))
        with pytest.raises(InstagramBlockedError):
            fetch_instagram_caption(POST_URL, "someone")
        assert "without a password" in caplog.text


def test_cli_prints_the_message(instagram, monkeypatch, capsys):
    instagram(answer(401))
    monkeypatch.setattr(sys, "argv", ["recipe-scraper", POST_URL])
    with pytest.raises(SystemExit) as info:
        cli.main()

    assert info.value.code == 1
    error = capsys.readouterr().err
    assert "[Error] Instagram blocked the request (401 Unauthorized)." in error
    assert "Traceback" not in error


def test_copied_caption_fallback():
    recipe = get_recipe_from_caption(SAMPLE_INSTAGRAM_CAPTION, url=POST_URL)
    assert len(recipe.ingredients) == 8
    assert recipe.src_url == POST_URL
