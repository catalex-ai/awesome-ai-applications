"""One twin folder per audience, each locked to its persona.

twin-agent/ answers with whichever persona the manager switched on. To be
reachable by several audiences at once (friends on WhatsApp, colleagues on
Slack), each needs its own twin: twins/<persona>/ is a copy of twin-agent/
whose tools can only ever load that persona."""
import json
import shutil
from pathlib import Path

from . import policy, store

PACKAGE = Path(__file__).resolve().parent.parent


def make(slug: str, package: Path = PACKAGE) -> dict:
    if policy.persona(slug) is None:
        return {"error": f"There is no persona called {slug}.", "personas": [p["slug"] for p in policy.personas()]}
    folder = package / "twins" / slug
    (folder / ".claude").mkdir(parents=True, exist_ok=True)
    if not (folder / "CLAUDE.md").exists():  # CatalEx adds its own block here
        shutil.copyfile(package / "twin-agent" / "CLAUDE.md", folder / "CLAUDE.md")
    shutil.copytree(package / "twin-agent" / ".claude" / "skills", folder / ".claude" / "skills", dirs_exist_ok=True)
    store.write_json(folder / ".claude" / "settings.json", {
        "enableAllProjectMcpServers": True,
        "permissions": {"allow": ["mcp__twin-read", "Skill(twin-reply)"]}})
    (folder / ".mcp.json").write_text(json.dumps({"mcpServers": {"twin-read": {
        "command": str(package / ".venv" / "bin" / "python"), "args": ["-m", "brainkit.mcp_read"],
        "env": {"PYTHONPATH": str(package), "TWIN_HOME": str(store.home().resolve()), "TWIN_PERSONA": slug}}}}, indent=2) + "\n",
        encoding="utf-8")
    return {"ok": True, "persona": slug, "folder": str(folder)}
