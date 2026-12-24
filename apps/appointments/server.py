"""The agents' booking tool, over stdio. CatalEx starts it with --person set to
whoever is writing."""
import argparse
import json
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from appointments import __version__  # noqa: E402
from appointments.tools import Session  # noqa: E402


def answer(session, message):
    method, params = message.get("method"), message.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                "serverInfo": {"name": "appointments", "version": __version__}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [{"name": name} | spec for name, spec in session.tools.items()]}
    if method == "tools/call":
        try:
            result = session.call(params.get("name"), params.get("arguments") or {})
        except Exception:
            traceback.print_exc(file=sys.stderr)
            result = {"done": False, "reason": "Something went wrong, and nothing is confirmed. Read the bookings again before saying anything changed."}
        return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}], "isError": False}
    raise LookupError(method)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", choices=("owner", "customer"), required=True)
    parser.add_argument("--person")
    parser.add_argument("--person-details")
    options = parser.parse_args()
    session = Session(options.role, options.person, options.person_details)
    for line in sys.stdin:
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if not isinstance(message, dict) or "id" not in message:
            continue
        reply = {"jsonrpc": "2.0", "id": message["id"]}
        try:
            reply["result"] = answer(session, message)
        except LookupError:
            reply["error"] = {"code": -32601, "message": "Unknown method"}
        print(json.dumps(reply, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
