import re
from collections.abc import Callable

from pytest import mark

from gitmentario.forge.base import (
    create_branch_name,
    create_commit_message,
    create_mr_title,
)
from gitmentario.utils import FALLBACK_NAME

BRANCH = re.compile(r"(?P<stem>.*)-\d{4}-\d{2}-\d{2}")


def stem_of(branch: str) -> str:
    """Return the branch name without its trailing date."""
    match = BRANCH.fullmatch(branch)
    assert match, f"no date at the end of {branch!r}"
    return match["stem"]


@mark.parametrize("create", [create_mr_title, create_commit_message])
@mark.parametrize(
    "author", ["Bob", "Bob Smith", "Dr. Bob", "bob_99", "Müller", "李", "अनिता"]
)
def test_message_names_the_author(create: Callable[[str], str], author: str) -> None:
    assert create(author) == f"💬 Add comment from {author}"


@mark.parametrize("create", [create_mr_title, create_commit_message])
@mark.parametrize(
    ("author", "expected"),
    [
        # Every form GitLab’s default pattern accepts for closing an issue
        ("Closes #1", "Closes 1"),
        ("Closes GL-1", "Closes GL 1"),
        ("Closes ABC-1", "Closes ABC 1"),
        ("Closes [issue:1]", "Closes issue 1"),
        ("Closes group/project#1", "Closes group project 1"),
        ("Closes https://a.b/c/-/issues/1", "Closes https a.b c issues 1"),
        ("[skip ci]", "skip ci"),
        ("[ci-skip]", "ci skip"),
        ("@someone", "someone"),
        ("x\n\nCo-authored-by: y <y@z>", "x Co authored by y y z"),
        # Nothing but rejected characters
        ("#@!", FALLBACK_NAME),
    ],
)
def test_message_cannot_carry_a_gitlab_command(
    create: Callable[[str], str], author: str, expected: str
) -> None:
    assert create(author) == f"💬 Add comment from {expected}"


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
