"""A small tool server for Claude Code (MCP over standard input and output).

    from kit import mcp

    @mcp.tool
    def add_note(text: str, tags: list[str] = []) -> str:
        '''Save a note.'''

    mcp.serve("notes")

Types and defaults come from the function's signature, the description from its
docstring. Raise mcp.Refused("plain words") to tell the agent why something didn't happen.
"""
import inspect
import json
import sys
import traceback
import types
import typing

TOOLS = {}
SIMPLE = {str: "string", int: "integer", float: "number", bool: "boolean", dict: "object", list: "array"}

UNIONS = [typing.Union, *([types.UnionType] if hasattr(types, "UnionType") else [])]  # X | Y needs Python 3.10


class Refused(Exception):
    """Something the agent should explain to the person, not a crash."""


def schema(kind):
    origin, args = typing.get_origin(kind), typing.get_args(kind)
    if origin in UNIONS:
        return schema(next(a for a in args if a is not type(None)))
    if origin is typing.Literal:
        return {"type": "string", "enum": list(args)}
    if origin is list:
        return {"type": "array", "items": schema(args[0])}
    return {"type": SIMPLE.get(origin or kind, "string")}


def tool(function):
    hints = typing.get_type_hints(function)
    parameters = inspect.signature(function).parameters
    TOOLS[function.__name__] = (function, {
        "name": function.__name__, "description": inspect.cleandoc(function.__doc__ or ""),
        "inputSchema": {"type": "object", "additionalProperties": False,
                        "properties": {n: schema(hints.get(n, str)) for n in parameters},
                        "required": [n for n, p in parameters.items() if p.default is p.empty]}})
    return function


def fits(value, wanted):
    kind = wanted["type"]
    if "enum" in wanted and value not in wanted["enum"]:
        return False
    if kind == "array":
        return isinstance(value, list) and all(fits(v, wanted["items"]) for v in value) if "items" in wanted else isinstance(value, list)
    if kind in ("integer", "number"):
        return isinstance(value, int if kind == "integer" else (int, float)) and not isinstance(value, bool)
    return isinstance(value, {"string": str, "boolean": bool, "object": dict}[kind])


def call(name, arguments):
    """(text, failed). Never raises, so one bad call can't stop the server."""
    if name not in TOOLS:
        return f"There is no tool called {name}.", True
    function, spec = TOOLS[name]
    wanted = spec["inputSchema"]
    arguments = {k: v for k, v in (arguments or {}).items() if v is not None}
    for key, value in arguments.items():
        if key not in wanted["properties"]:
            return f"{name} has no argument called {key}.", True
        if not fits(value, wanted["properties"][key]):
            return f"{key} should be {json.dumps(wanted['properties'][key])}.", True
    missing = [k for k in wanted["required"] if k not in arguments]
    if missing:
        return f"{name} needs {', '.join(missing)}.", True
    try:
        result = function(**arguments)
    except Refused as reason:
        return str(reason), True
    except Exception as problem:  # the details go to the log, not into a chat
        traceback.print_exc(file=sys.stderr)
        return f"That didn't work because of a fault in the tool ({type(problem).__name__}). Nothing else is known.", True
    return result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=1, default=str), False


def answer(message, name):
    method, params = message.get("method"), message.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                "serverInfo": {"name": name, "version": "1"}}
    if method == "tools/list":
        return {"tools": [spec for _, spec in TOOLS.values()]}
    if method == "tools/call":
        text, failed = call(params.get("name"), params.get("arguments"))
        return {"content": [{"type": "text", "text": text}], "isError": failed}
    return {} if method == "ping" else None


def serve(name, source=None, out=None):
    source, out = source or sys.stdin, out or sys.stdout
    if out is sys.stdout:
        sys.stdout = sys.stderr  # a stray print must not break the protocol
    for line in source:
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if not isinstance(message, dict) or "id" not in message or "method" not in message:
            continue
        result = answer(message, name)
        body = {"result": result} if result is not None else {"error": {"code": -32601, "message": "Unknown method"}}
        out.write(json.dumps({"jsonrpc": "2.0", "id": message["id"], **body}, ensure_ascii=False) + "\n")
        out.flush()
