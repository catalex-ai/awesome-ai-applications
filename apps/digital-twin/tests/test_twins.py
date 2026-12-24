import json

import pytest

from brainkit import policy, store, twins


@pytest.fixture(autouse=True)
def twin_home(tmp_path, monkeypatch):
    monkeypatch.setenv("TWIN_HOME", str(tmp_path / "brain"))
    monkeypatch.delenv("TWIN_PERSONA", raising=False)
    policy.create_persona("personal", "friends", "", "")
    policy.create_persona("professional", "colleagues", "", "")
    policy.set_active("personal")


def test_pinned_persona_ignores_the_active_one(monkeypatch):
    monkeypatch.setenv("TWIN_PERSONA", "professional")
    assert policy.active() == "professional"
    policy.set_active("personal")
    assert policy.active() == "professional"


@pytest.mark.parametrize("slug", ["ghost", ""])
def test_a_missing_pinned_persona_never_falls_back(monkeypatch, slug):
    monkeypatch.setenv("TWIN_PERSONA", slug)
    with pytest.raises(policy.NoActivePersona):
        policy.active()


def test_make_locks_the_folder_to_one_persona(tmp_path):
    package = tmp_path / "package"
    skill = package / "twin-agent/.claude/skills/twin-reply"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("reply")
    (package / "twin-agent/CLAUDE.md").write_text("twin")
    made = twins.make("professional", package)
    folder = package / "twins/professional"
    assert made == {"ok": True, "persona": "professional", "folder": str(folder)}
    env = json.loads((folder / ".mcp.json").read_text())["mcpServers"]["twin-read"]["env"]
    assert env["TWIN_PERSONA"] == "professional" and env["TWIN_HOME"] == str(store.home().resolve())
    (folder / "CLAUDE.md").write_text("twin with a CatalEx block")
    twins.make("professional", package)
    assert (folder / "CLAUDE.md").read_text() == "twin with a CatalEx block"
    assert (folder / ".claude/skills/twin-reply/SKILL.md").read_text() == "reply"


def test_make_refuses_an_unknown_persona(tmp_path):
    assert twins.make("ghost", tmp_path)["personas"] == ["personal", "professional"]
    assert not (tmp_path / "twins").exists()
