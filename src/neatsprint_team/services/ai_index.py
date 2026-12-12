"""Team documents for the assistant (P3-T05, ADR-046).

"Who is on this team?" needs the member list *with names*, and the team service only stores ids.
So indexing resolves names through IAM's internal lookup (best effort, ids when it is unavailable)
and pushes one document per team, re-indexed whenever the team or its membership changes.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any
from uuid import UUID

import httpx

from neatsprint_team.settings import Settings

logger = logging.getLogger(__name__)

TEAM_SOURCE = "team.team"
TEAM_PERMISSION = "team:team:view"


def team_document(
    team: Any, members: Sequence[Any], names: dict[str, str]
) -> dict[str, Any]:
    """The document body for one team; pure so the shape is unit-tested."""
    lines = [f"Team {team.name}", f"Status: {'archived' if team.is_archived else 'active'}"]
    lead = getattr(team, "lead_id", None)
    if lead:
        lead_name = names.get(str(lead))
        lines.append(f"Lead: {lead_name or lead}")
    description = (team.description or "").strip()
    lines.append("")
    lines.append(description if description else "(no description)")
    lines.append("")
    if members:
        lines.append("Members:")
        for member in members:
            name = names.get(str(member.user_id))
            label = name or str(member.user_id)
            lines.append(f"- {label} ({member.role_in_team})")
    else:
        lines.append("Members: none recorded")
    return {
        "source": TEAM_SOURCE,
        "source_id": str(team.id),
        "title": f"Team {team.name}",
        "content": "\n".join(lines),
        "required_permission": TEAM_PERMISSION,
        "project_id": None,
        "owner_id": None,
    }


async def _names(settings: Settings, tenant_id: UUID, user_ids: list[str]) -> dict[str, str]:
    token = settings.bootstrap_token
    if not token or not user_ids:
        return {}
    try:
        async with httpx.AsyncClient(timeout=settings.ai_index_timeout_seconds) as client:
            response = await client.post(
                f"{settings.iam_internal_url}/internal/users/lookup",
                json={"tenant_id": str(tenant_id), "user_ids": user_ids},
                headers={"X-Bootstrap-Token": token},
            )
    except httpx.HTTPError:
        return {}
    if response.status_code != 200:
        return {}
    payload = response.json()
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        return {}
    return {
        str(row["id"]): str(row["full_name"])
        for row in rows
        if isinstance(row, dict) and row.get("id") and row.get("full_name")
    }


async def index_team(
    settings: Settings, *, tenant_id: UUID, team: Any, members: Sequence[Any]
) -> None:
    if not settings.ai_index_enabled:
        return
    token = settings.bootstrap_token
    if not token:
        return
    user_ids = [str(member.user_id) for member in members]
    if team.lead_id:
        user_ids.append(str(team.lead_id))
    names = await _names(settings, tenant_id, user_ids)
    try:
        async with httpx.AsyncClient(timeout=settings.ai_index_timeout_seconds) as client:
            await client.post(
                f"{settings.ai_internal_url}/internal/documents",
                json={
                    "tenant_id": str(tenant_id),
                    **team_document(team, members, names),
                },
                headers={"X-Service-Token": token},
            )
    except httpx.HTTPError:
        logger.warning("ai_index_failed", extra={"source": TEAM_SOURCE})
