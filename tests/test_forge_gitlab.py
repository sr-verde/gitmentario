from logging import getLogger
from typing import Any

from pydantic import AnyHttpUrl, SecretStr
from pytest import MonkeyPatch
from requests import PreparedRequest, Response
from requests.adapters import HTTPAdapter

from gitmentario.forge.gitlab import GitlabClient
from gitmentario.settings import ForgeConfig

FORM_TIMEOUT = 15
"""Seconds after which the comment form of the Hugo example gives up."""


def test_requests_time_out_before_the_form_does(monkeypatch: MonkeyPatch) -> None:
    timeouts: list[float | None] = []

    def send(self: HTTPAdapter, request: PreparedRequest, **kwargs: Any) -> Response:
        timeouts.append(kwargs["timeout"])
        response = Response()
        response.status_code = 200
        response.headers["Content-Type"] = "application/json"
        response._content = b'{"id": 1}'
        return response

    monkeypatch.setattr(HTTPAdapter, "send", send)
    config = ForgeConfig(
        type="gitlab",
        auth_token=SecretStr("token"),
        project_id=1,
        base_url=AnyHttpUrl("https://gitlab.example.com"),
    )
    # Loads the project, which takes one request
    GitlabClient(config, "main", getLogger(__name__))
    assert [t is not None and 0 < t < FORM_TIMEOUT for t in timeouts] == [True]
