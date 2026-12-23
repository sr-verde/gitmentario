from helpers import REQUIRED_ENV
from pydantic import ValidationError
from pytest import MonkeyPatch, mark, raises

from gitmentario.settings import Settings


def build_settings(monkeypatch: MonkeyPatch, **env: str) -> Settings:
    for key, value in {**REQUIRED_ENV, **env}.items():
        monkeypatch.setenv(key, value)
    # _env_file=None so a developer's local .env cannot influence the result
    return Settings(_env_file=None)  # type: ignore[call-arg]


def test_allowed_origins_defaults_to_empty(monkeypatch: MonkeyPatch) -> None:
    assert build_settings(monkeypatch).allowed_origins == ()


@mark.parametrize(
    ("raw", "expected"),
    [
        ("https://example.com", ("https://example.com",)),
        (
            "https://example.com,https://www.example.com",
            ("https://example.com", "https://www.example.com"),
        ),
        # Whitespace around entries is tolerated
        (
            "https://example.com , https://www.example.com",
            ("https://example.com", "https://www.example.com"),
        ),
        # A browser sends Origin without a trailing slash, so one must be stripped
        ("https://example.com/", ("https://example.com",)),
        ("", ()),
    ],
)
def test_allowed_origins_parsed_from_comma_separated_env(
    monkeypatch: MonkeyPatch, raw: str, expected: tuple[str, ...]
) -> None:
    settings = build_settings(monkeypatch, ALLOWED_ORIGINS=raw)
    assert settings.allowed_origins == expected


@mark.parametrize(
    ("raw", "expected"),
    [
        ("INFO", "INFO"),
        ("info", "INFO"),
        ("Debug", "DEBUG"),
        ("  warning  ", "WARNING"),
    ],
)
def test_log_level_ignores_case_and_surrounding_whitespace(
    monkeypatch: MonkeyPatch, raw: str, expected: str
) -> None:
    assert build_settings(monkeypatch, LOG_LEVEL=raw).log_level == expected


@mark.parametrize("raw", ["verbose", "", "10", "IN FO"])
def test_unknown_log_levels_rejected(monkeypatch: MonkeyPatch, raw: str) -> None:
    with raises(ValidationError):
        build_settings(monkeypatch, LOG_LEVEL=raw)
