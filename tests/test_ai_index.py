"""Team documents (`P3-T05`)."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

from neatsprint_team.services.ai_index import TEAM_PERMISSION, TEAM_SOURCE, team_document


def _member(role: str = "MEMBER") -> SimpleNamespace:
    return SimpleNamespace(user_id=uuid4(), role_in_team=role)


def test_team_document_names_its_members() -> None:
    lead = _member("LEAD")
    analyst = _member()
    team = SimpleNamespace(
        id=uuid4(),
        name="Platform",
        description="Owns the gateway and the identity platform.",
        lead_id=lead.user_id,
        is_archived=False,
    )
    names = {str(lead.user_id): "Olivia Owner", str(analyst.user_id): "Mia Chen"}

    document = team_document(team, [lead, analyst], names)

    assert document["source"] == TEAM_SOURCE
    assert document["required_permission"] == TEAM_PERMISSION
    assert document["title"] == "Team Platform"
    assert document["owner_id"] is None
    assert "Lead: Olivia Owner" in document["content"]
    assert "- Mia Chen (MEMBER)" in document["content"]
    assert "Owns the gateway" in document["content"]


def test_members_fall_back_to_ids_when_names_are_unavailable() -> None:
    member = _member("MEMBER")
    team = SimpleNamespace(
        id=uuid4(), name="QA", description=None, lead_id=None, is_archived=True
    )
    document = team_document(team, [member], {})
    assert f"- {member.user_id} (MEMBER)" in document["content"]
    assert "Status: archived" in document["content"]
    assert "(no description)" in document["content"]


def test_an_empty_team_says_so() -> None:
    team = SimpleNamespace(
        id=uuid4(), name="Empty", description="", lead_id=None, is_archived=False
    )
    assert "Members: none recorded" in team_document(team, [], {})["content"]
