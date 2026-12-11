"""A small MCP server over stdio, using only the Python standard library.

It covers what a tools-only server needs (initialize, ping, tools/list, tools/call), so the team-context
plugin runs with a plain Python install: no pip, no virtual environment, no first-run download.
Messages are JSON-RPC 2.0, one per line, as the MCP stdio transport specifies.
"""
from __future__ import annotations

import inspect
import json
import sys
import traceback

# Newest first. We answer with the version the client asks for when we know it.
PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


class ToolError(Exception):
    """A problem to report to the user as the tool's result (isError), not as a protocol error."""


class StdioServer:
    def __init__(self, name: str, version: str, instructions: str = ""):
        self.name, self.version, self.instructions = name, version, instructions
        self.tools: dict[str, dict] = {}

    def tool(self, properties: dict, required: tuple = ()):
        """Register a tool: its name is the function's name, its description the docstring.

        properties is a JSON Schema 'properties' object."""
        def register(fn):
            name = fn.__name__
            self.tools[name] = {
                "fn": fn,
                "schema": {
                    "name": name,
                    "description": inspect.cleandoc(fn.__doc__ or name),
                    "inputSchema": {"type": "object", "properties": properties,
                                    "required": list(required), "additionalProperties": False},
                },
            }
            return fn
        return register

    # ------------------------------------------------------------------ protocol

    def handle(self, msg) -> dict | None:
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            return _error(msg.get("id") if isinstance(msg, dict) else None, -32600, "Invalid request")
        if "id" not in msg:  # a notification (initialized, cancelled, ...): nothing to answer
            return None
        mid, method, params = msg["id"], msg.get("method"), msg.get("params") or {}
        try:
            if method == "initialize":
                asked = params.get("protocolVersion")
                result = {
                    "protocolVersion": asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": self.name, "version": self.version},
                }
                if self.instructions:
                    result["instructions"] = self.instructions
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": [t["schema"] for t in self.tools.values()]}
            elif method == "tools/call":
                tool = self.tools.get(params.get("name"))
                if tool is None:
                    return _error(mid, -32602, f"Unknown tool: {params.get('name')}")
                result = self._call(tool, params.get("arguments") or {})
            else:
                return _error(mid, -32601, f"Method not found: {method}")
        except Exception:  # never let one bad message stop the server
            traceback.print_exc(file=sys.stderr)
            return _error(mid, -32603, "Internal error")
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def _call(self, tool: dict, args) -> dict:
        schema = tool["schema"]["inputSchema"]
        try:
            if not isinstance(args, dict):
                raise ToolError("Arguments must be an object.")
            unknown = set(args) - set(schema["properties"])
            if unknown:
                raise ToolError(f"Unknown argument(s): {', '.join(sorted(unknown))}")
            missing = [k for k in schema["required"] if k not in args]
            if missing:
                raise ToolError(f"Missing argument(s): {', '.join(missing)}")
            clean = {k: _coerce(v, schema["properties"][k], k) for k, v in args.items()}
            text = tool["fn"](**clean)
            return {"content": [{"type": "text", "text": str(text)}], "isError": False}
        except ToolError as e:
            return {"content": [{"type": "text", "text": str(e)}], "isError": True}
        except Exception as e:
            traceback.print_exc(file=sys.stderr)
            return {"content": [{"type": "text", "text": f"Unexpected error in {tool['schema']['name']}: "
                                                         f"{type(e).__name__}"}], "isError": True}

    def run(self):
        """Serve until the client closes stdin. Only protocol messages go to stdout; logs go to stderr."""
        stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
        while True:
            raw = stdin.readline()
            if not raw:
                return
            if not raw.strip():
                continue
            try:
                msg = json.loads(raw)
            except ValueError:
                self._send(stdout, _error(None, -32700, "Parse error"))
                continue
            replies = [self.handle(m) for m in msg] if isinstance(msg, list) else [self.handle(msg)]
            replies = [r for r in replies if r is not None]
            if replies:
                self._send(stdout, replies if isinstance(msg, list) else replies[0])

    @staticmethod
    def _send(stdout, obj):
        stdout.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n")
        stdout.flush()


def _error(mid, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def _coerce(value, prop: dict, name: str):
    """Accept what the schema asks for, and forgive common near-misses (a number sent as a string...)."""
    kind = prop.get("type")
    if kind == "string":
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return str(value)
        if not isinstance(value, str):
            raise ToolError(f"{name} must be a string.")
    elif kind == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.strip().lower() in ("true", "false", "yes", "no", "1", "0"):
            return value.strip().lower() in ("true", "yes", "1")
        if isinstance(value, int):
            return bool(value)
        raise ToolError(f"{name} must be true or false.")
    elif kind == "integer":
        if isinstance(value, bool):
            raise ToolError(f"{name} must be a whole number.")
        try:
            return int(value)
        except (TypeError, ValueError):
            raise ToolError(f"{name} must be a whole number.") from None
    elif kind == "array":
        if isinstance(value, (str, int)):
            value = [value]
        if not isinstance(value, list):
            raise ToolError(f"{name} must be a list.")
        item = prop.get("items", {})
        return [_coerce(v, item, name) for v in value]
    return value
