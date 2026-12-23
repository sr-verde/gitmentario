import re

from pytest import mark

from gitmentario.forge.base import create_branch_name
from gitmentario.utils import FALLBACK_NAME

BRANCH = re.compile(r"(?P<stem>.*)-\d{4}-\d{2}-\d{2}")


def stem_of(branch: str) -> str:
    """Return the branch name without its trailing date."""
    match = BRANCH.fullmatch(branch)
    assert match, f"no date at the end of {branch!r}"
    return match["stem"]


@mark.parametrize(
    ("author", "expected"),
    [
        ("Bob", "Bob"),
        ("Bob Smith", "Bob-Smith"),
        ("李", FALLBACK_NAME),
    ],
)
def test_first_branch_is_named_after_the_author(author: str, expected: str) -> None:
    assert stem_of(create_branch_name(author)) == expected


@mark.parametrize(
    ("author", "expected"),
    [
        ("Bob", "Bob-1"),
        # Nothing survives sanitizing, so the suffix belongs to the fallback
        ("李", f"{FALLBACK_NAME}-1"),
        ("Анна", f"{FALLBACK_NAME}-1"),
    ],
)
def test_suffix_follows_the_sanitized_name(author: str, expected: str) -> None:
    assert stem_of(create_branch_name(author, suffix=1)) == expected


@mark.parametrize(
    ("author", "expected"),
    [
        ("a..b", "a.b"),
        ("a...b", "a.b"),
        # The filtered character joins the dots
        ("a.!.b", "a.b"),
        ("-x", "x"),
        ("--force", "force"),
        ("!.hidden", "hidden"),
        ("!.-.x", "x"),
        # Nothing but rejected characters
        ("-", FALLBACK_NAME),
        ("!.!", FALLBACK_NAME),
    ],
)
def test_parts_git_rejects_are_removed(author: str, expected: str) -> None:
    """Git forbids `..` and a leading dot, and GitLab a leading dash as well."""
    assert stem_of(create_branch_name(author)) == expected


@mark.parametrize("author", ["a.b", "a-b", "a_b", "x-", "(x)"])
def test_harmless_punctuation_is_kept(author: str) -> None:
    assert stem_of(create_branch_name(author)) == author
