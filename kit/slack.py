"""Slack through the person's own small Slack app, for work that involves the whole team.

CatalEx connects an agent to Slack for the person who set it up. This lets the agent also
message colleagues and read their replies.

  python3 kit/slack.py setup | status | forget

An app says what it needs before setup, in slack.json beside kit/:
  {"name": "Standup", "bot": ["chat:write", "im:write", "im:history", "users:read"], "user": []}
"""
import getpass
import json
import sys
from pathlib import Path
from urllib.parse import quote

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kit import keys, store, web
from kit.mcp import Refused

API = "https://slack.com/api/"
WHY = {"not_in_channel": "The Slack app isn't in that channel. Invite it there with /invite.", "channel_not_found": "I can't see that channel. Invite the Slack app there first.",
       "missing_scope": "The Slack app lacks a permission. Run its setup again.", "invalid_auth": "Slack no longer accepts the saved key. Run the Slack setup again.",
       "token_revoked": "Slack no longer accepts the saved key. Run the Slack setup again.", "account_inactive": "Slack no longer accepts the saved key. Run the Slack setup again."}


def call(method, as_user=False, **fields):
    saved = keys.load("slack") or {}
    token = saved.get("user" if as_user else "bot")
    if not token:
        raise Refused("Slack isn't connected yet. On the Mac, in this agent's folder, run: python3 kit/slack.py setup")
    form = {k: json.dumps(v) if isinstance(v, (list, dict, bool)) else v for k, v in fields.items() if v is not None}
    reply = web.ask("Slack", "POST", API + method, {"Authorization": f"Bearer {token}"}, form=form)
    if not reply.get("ok"):
        code = str(reply.get("error", "unknown"))
        raise web.Failed(WHY.get(code, f"Slack refused that ({code})."), 200)
    return reply


def pages(method, key, most=1000, **fields):
    found, cursor = [], None
    while len(found) < most:
        reply = call(method, cursor=cursor, limit=min(200, most), **fields)
        found += reply.get(key, [])
        cursor = (reply.get("response_metadata") or {}).get("next_cursor")
        if not cursor:
            break
    return found[:most]


def people(as_user=False):
    """{user id: name} of the workspace's real, active members."""
    return {u["id"]: (u.get("profile") or {}).get("display_name") or u.get("real_name") or u["name"] for u in pages("users.list", "members", 5000, as_user=as_user)
            if not (u.get("deleted") or u.get("is_bot") or u["id"] == "USLACKBOT")}


def post(channel, text, thread=None, as_user=False):
    """Post and return the message's ts. A user id as the channel is a direct message."""
    if channel.startswith("U") or channel.startswith("W"):
        channel = call("conversations.open", as_user, users=channel)["channel"]["id"]
    sent = call("chat.postMessage", as_user, channel=channel, text=text, thread_ts=thread, unfurl_links=False)
    return sent["channel"], sent["ts"]


def replies(channel, ts, after=None, as_user=False):
    return [m for m in pages("conversations.replies", "messages", as_user=as_user, channel=channel, ts=ts, oldest=after) if m["ts"] != ts]


def history(channel, after=None, as_user=False):
    """Messages after a ts, oldest first."""
    return sorted(pages("conversations.history", "messages", as_user=as_user, channel=channel, oldest=after), key=lambda m: float(m["ts"]))


def link(channel, ts, as_user=False):
    return call("chat.getPermalink", as_user, channel=channel, message_ts=ts)["permalink"]


def needs():
    file = store.HOME / "slack.json"
    if not file.exists():
        raise SystemExit("This agent doesn't use Slack directly.")
    return json.loads(file.read_text())


def manifest(wants):
    scopes = {k: sorted(v) for k, v in (("bot", wants.get("bot")), ("user", wants.get("user"))) if v}
    features = {"bot_user": {"display_name": wants["name"], "always_online": True}, "app_home": {"messages_tab_enabled": True, "messages_tab_read_only_enabled": False}} if "bot" in scopes else {}
    return {"display_information": {"name": wants["name"]}, "features": features, "oauth_config": {"scopes": scopes},
            "settings": {"org_deploy_enabled": False, "socket_mode_enabled": False, "token_rotation_enabled": False}}


def setup():
    wants, saved = needs(), {}
    print("1. Open this link, choose your workspace and create the app:\n   https://api.slack.com/apps?new_app=1&manifest_json=" + quote(json.dumps(manifest(wants))))
    print("2. In the app, open OAuth & Permissions and press Install.")
    for kind, prefix, label in (("bot", "xoxb-", "Bot User OAuth Token"), ("user", "xoxp-", "User OAuth Token")):
        if wants.get(kind):
            token = getpass.getpass(f"3. Paste the {label} (it stays hidden): ").strip()
            if not token.startswith(prefix):
                raise SystemExit(f"That isn't a {label}: it starts with {prefix}")
            who = web.ask("Slack", "POST", API + "auth.test", {"Authorization": f"Bearer {token}"}, form={})
            if not who.get("ok"):
                raise SystemExit("Slack didn't accept that token.")
            saved[kind] = token
            store.setting(f"slack_{kind}_id", who["user_id"])
            print(f"   Connected to {who['team']} as {who['user']}.")
    keys.save("slack", saved)


def main(argv):
    command = argv[0] if argv else ""
    if command == "setup":
        setup()
    elif command == "status":
        for kind in keys.load("slack") or {}:
            who = call("auth.test", as_user=kind == "user")
            print(f"{kind}: connected to {who['team']} as {who['user']}")
        if not keys.load("slack"):
            print("not connected")
    elif command == "forget":
        keys.forget("slack")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Refused as problem:
        raise SystemExit(str(problem)) from None
