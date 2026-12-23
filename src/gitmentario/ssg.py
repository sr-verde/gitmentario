import re
from datetime import UTC, datetime
from pathlib import PurePosixPath

import yaml

from .models import Comment
from .utils import FALLBACK_NAME, check_repo_relative, rfc3339, safe_name

_SHORTCODE = re.compile(
    r"""
      (?P<literal>
          \{\{</\*(?!/>\}\}).*?\*/>\}\}
        | \{\{%/\*(?!/%\}\}).*?\*/%\}\}
      )
    | \{\{<(?P<angle>.*?)>\}\}
    | \{\{%(?P<percent>.*?)%\}\}
    | \{\{(?=[<%])
    """,
    re.DOTALL | re.VERBOSE,
)

# A line that may open or close a code fence. The prefix covers indentation and
# the containers a fence can be nested in: quotes, lists, definitions, footnotes
_FENCE_LINE = re.compile(
    r"""
    (?P<prefix>(?:
        [ \t\v\f>]
      | [-*+:](?=[ \t])
      | \d{1,9}[.)](?=[ \t])
      | \[\^(?:\\.|[^\]\\\n])*\]:
    )*)
    (?P<fence>`{3,}|~{3,})
    (?P<info>.*)
    """,
    re.DOTALL | re.VERBOSE,
)
# One more space turns a fence into an indented code block
_MAX_FENCE_INDENT = 3


def _neutralise(match: re.Match[str]) -> str:
    """Return the inert replacement for one ``_SHORTCODE`` match."""
    if match["literal"] is not None:
        return match[0]
    if match["angle"] is not None:
        return "{{</*" + match["angle"] + "*/>}}"
    if match["percent"] is not None:
        return "{{%/*" + match["percent"] + "*/%}}"
    return "&#123;&#123;"


def escape_shortcodes(text: str) -> str:
    """Render Hugo shortcodes in ``text`` inert without changing what a reader sees.

    Well-formed shortcodes are rewritten to Hugo’s documented literal form
    (``{{</* ... */>}}``), which displays correctly in prose and in code blocks.
    Literal forms Hugo accepts are kept as they are. Openers without a closing
    delimiter, including literal forms that are never closed, have no such form
    and are broken with a character reference instead.

    Args:
        text (str): Untrusted comment body.

    Returns:
        str: The body with every shortcode delimiter neutralised.
    """
    return _SHORTCODE.sub(_neutralise, text)


def _closes_fence(match: re.Match[str], open_fence: str) -> bool:
    """Tell whether a ``_FENCE_LINE`` match closes the unindented ``open_fence``."""
    prefix = match["prefix"]
    return (
        len(prefix) <= _MAX_FENCE_INDENT
        and not prefix.strip(" ")
        and match["fence"].startswith(open_fence)
        and not match["info"].strip(" \t\r")
    )


def strip_code_fence_options(text: str) -> str:
    """Remove the ``{...}`` options from the opening line of every code fence.

    Hugo aborts the whole build when it cannot parse a fence option. The language
    is kept; everything from the first brace to the end of the line is dropped.

    Fences shown as an example inside a longer fence are left alone, but only
    where the outer fence certainly ends at its closing line. That holds until an
    indented or nested fence, or HTML, appears. From then on the options are always
    removed, because losing a little text is better than losing the build.

    The summary divider ``<!--more-->`` becomes ``<!-- more -->``. Hugo breaks the
    line at a divider, so the text after it could open a fence unnoticed.

    Args:
        text (str): Untrusted comment body, before shortcodes are escaped.

    Returns:
        str: The body without code fence options.
    """
    # Not removed, because that could put another divider together
    text = text.replace("<!--more-->", "<!-- more -->")
    lines: list[str] = []
    open_fence = ""
    certain = True
    # Not splitlines(), which also splits where Markdown does not
    for line in text.split("\n"):
        match = _FENCE_LINE.match(line)
        if open_fence:
            if match and _closes_fence(match, open_fence):
                open_fence = ""
            lines.append(line)
            continue
        certain = certain and not line.lstrip().startswith("<")
        # Backticks after a backtick fence make it inline code
        if match is None or (match["fence"][0] == "`" and "`" in match["info"]):
            lines.append(line)
            continue
        certain = certain and not match["prefix"]
        if certain:
            open_fence = match["fence"]
        language, brace, _ = match["info"].partition("{")
        opener = match["prefix"] + match["fence"] + language.rstrip()
        lines.append(opener if brace else line)
    return "\n".join(lines)


def prepare_comment_markdown(
    comment: Comment, content_dir: PurePosixPath, comments_dir: PurePosixPath
) -> tuple[str, str]:
    """Generate a Markdown file representation of a comment with YAML frontmatter.

    Creates a unique filename using the current UTC timestamp and a sanitized
    author name, and formats the comment data into Markdown with a YAML
    frontmatter block. Returns the repo-relative file path and the Markdown
    content as a string; does not touch the local filesystem.

    Args:
        comment (Comment): The comment object containing at least `author`,
            `message`, `archetype`, and `page_id` attributes.
        content_dir (PurePosixPath): Repo-relative path to the content directory
            of the website.
        comments_dir (PurePosixPath): Subdirectory under the page where comments
            are stored.

    Returns:
        tuple[str, str]: A tuple containing:
            - The repo-relative Markdown file path (str).
            - The Markdown content with YAML frontmatter (str).

    Raises:
        ValueError: If the assembled path would escape ``content_dir``.
    """
    comments_dir_path = content_dir / comment.archetype / comment.page_id / comments_dir
    timestamp = datetime.now(UTC)
    name = safe_name(comment.author, fallback=FALLBACK_NAME)
    file_path = comments_dir_path / f"{timestamp.strftime('%Y%m%d%H%M%S')}_{name}.md"
    # Defence in depth: Ensure concatenated path is still in comment dir
    check_repo_relative(file_path)
    if not file_path.is_relative_to(content_dir):
        raise ValueError(f"Refusing to write outside '{content_dir}'")
    frontmatter = yaml.safe_dump(
        {"author": comment.author, "date": rfc3339(timestamp)},
        sort_keys=False,
        default_flow_style=False,
        allow_unicode=True,
    )
    body = escape_shortcodes(strip_code_fence_options(comment.message))
    md_content = f"---\n{frontmatter}---\n\n{body}\n"
    return (str(file_path), md_content)
