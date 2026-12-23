import asyncio
import sys
from collections.abc import Iterator
from importlib import import_module
from pathlib import Path
from threading import Barrier
from types import ModuleType
from unittest.mock import Mock

from helpers import REQUIRED_ENV
from httpx import ASGITransport, AsyncClient, Response
from pytest import MonkeyPatch, fixture

from gitmentario.settings import get_settings

COMMENT = {"author": "Test", "message": "hello", "page_id": "my-post"}


@fixture
def main(monkeypatch: MonkeyPatch, tmp_path: Path) -> Iterator[ModuleType]:
    """Import the app, which reads its settings and contacts the forge on import."""
    for key, value in {**REQUIRED_ENV, "GIT_PUSH": "true"}.items():
        monkeypatch.setenv(key, value)
    # Away from a developer’s local .env
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("gitmentario.forge.gitlab.GitlabClient", Mock())
    get_settings.cache_clear()
    sys.modules.pop("gitmentario.main", None)
    yield import_module("gitmentario.main")
    sys.modules.pop("gitmentario.main", None)
    get_settings.cache_clear()


def post_at_once(main: ModuleType, count: int) -> list[Response]:
    """Post ``count`` comments concurrently."""

    async def post_all() -> list[Response]:
        transport = ASGITransport(app=main.app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            posts = (client.post("/comment", json=COMMENT) for _ in range(count))
            return await asyncio.gather(*posts)

    return asyncio.run(post_all())


def test_waiting_for_the_forge_does_not_block_other_comments(
    main: ModuleType, monkeypatch: MonkeyPatch
) -> None:
    """The barrier only opens once both comments wait for the forge."""
    barrier = Barrier(2, timeout=2)
    forge = Mock()
    forge.push_to_default_branch.side_effect = lambda *_: barrier.wait()
    monkeypatch.setattr(main, "forge_client", forge)
    assert [r.status_code for r in post_at_once(main, 2)] == [200, 200]
