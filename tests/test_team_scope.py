"""Team scope excludes tenant owners from another user's team monitoring."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from neatsprint_lib.errors import ApiError

from neatsprint_team.api import router as router_module
from neatsprint_team.api.router import _non_owner_user_ids

TENANT = UUID("018f0a00-0000-7000-8000-000000000001")


def _request(token: str | None) -> SimpleNamespace:
    return SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                settings=SimpleNamespace(
                    bootstrap_token=token,
                    service_token=None,
                    iam_internal_url="http://neatsprint-iam:8000",
                )
            )
        )
    )


def _use_transport(monkeypatch: pytest.MonkeyPatch, handler: object) -> None:
    real_client = httpx.AsyncClient

    def _client(**kwargs: object) -> httpx.AsyncClient:
        return real_client(transport=httpx.MockTransport(handler), **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(router_module.httpx, "AsyncClient", _client)


async def test_owner_is_removed_from_team_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    owner, teammate = uuid4(), uuid4()
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["token"] = request.headers.get("X-Bootstrap-Token")
        body = request.read().decode()
        seen["body"] = body
        return httpx.Response(
            200,
            json={
                "data": [
                    {"id": str(owner), "roles": ["OWNER"]},
                    {"id": str(teammate), "roles": ["MEMBER"]},
                ]
            },
        )

    _use_transport(monkeypatch, handler)
    result = await _non_owner_user_ids(_request("bootstrap-token"), TENANT, {owner, teammate})
    assert result == {teammate}
    assert seen["url"] == "http://neatsprint-iam:8000/internal/users/lookup"
    assert seen["token"] == "bootstrap-token"
    assert str(owner) in str(seen["body"])


async def test_scope_lookup_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"code": "dependency_unavailable"})

    _use_transport(monkeypatch, handler)
    with pytest.raises(ApiError) as caught:
        await _non_owner_user_ids(_request("bootstrap-token"), TENANT, {uuid4()})
    assert caught.value.status == 503


async def test_missing_lookup_token_fails_closed() -> None:
    with pytest.raises(ApiError) as caught:
        await _non_owner_user_ids(_request(token=None), TENANT, {uuid4()})
    assert caught.value.status == 503


async def test_no_other_users_skips_lookup() -> None:
    assert await _non_owner_user_ids(_request(token=None), TENANT, set()) == set()
