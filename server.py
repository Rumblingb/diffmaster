#!/usr/bin/env python3
"""
DiffMaster MCP Server — side-by-side diff viewer for code, text, JSON, CSV.
Supports line, word, and character diff modes.

Pricing:
  Free: 50 calls/hour
  Pro: $9/mo unlimited (key: PROL_AGENTPAY_DEMO)
"""

import asyncio
import json
import os
import sys
import time
from collections import defaultdict

# Rate limiting
RATE_WINDOW = 3600
FREE_LIMIT = 50
_free_calls = defaultdict(list)


def _rate_limited(client_id: str) -> bool:
    now = time.time()
    calls = _free_calls[client_id]
    calls[:] = [t for t in calls if now - t < RATE_WINDOW]
    if len(calls) >= FREE_LIMIT:
        return True
    calls.append(now)
    return False


def _is_pro() -> bool:
    return os.environ.get("PROL_AGENTPAY_DEMO", "") == "PROL_AGENTPAY_DEMO"


def _diff_lines(a: str, b: str):
    import difflib
    return list(difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm=""))


def _diff_words(a: str, b: str):
    import difflib
    a_words = a.split()
    b_words = b.split()
    sm = difflib.SequenceMatcher(None, a_words, b_words)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace":
            out.append(f"- {' '.join(a_words[i1:i2])}")
            out.append(f"+ {' '.join(b_words[j1:j2])}")
        elif tag == "delete":
            out.append(f"- {' '.join(a_words[i1:i2])}")
        elif tag == "insert":
            out.append(f"+ {' '.join(b_words[j1:j2])}")
        elif tag == "equal":
            out.append(f"  {' '.join(a_words[i1:i2])}")
    return out


def _diff_chars(a: str, b: str):
    import difflib
    sm = difflib.SequenceMatcher(None, a, b)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace":
            out.append(f"- {a[i1:i2]}")
            out.append(f"+ {b[j1:j2]}")
        elif tag == "delete":
            out.append(f"- {a[i1:i2]}")
        elif tag == "insert":
            out.append(f"+ {b[j1:j2]}")
        elif tag == "equal":
            out.append(f"  {a[i1:i2]}")
    return out


TOOLS = [
    {
        "name": "diff_text",
        "description": "Generate a diff between two text blocks. Supports line/word/char modes and unified/side-by-side/json output.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text1": {"type": "string"},
                "text2": {"type": "string"},
                "mode": {"type": "string", "enum": ["line", "word", "char"], "default": "line"},
                "format": {"type": "string", "enum": ["unified", "side-by-side", "json"], "default": "unified"},
            },
            "required": ["text1", "text2"],
        },
    }
]


def _handle_tool_call(name: str, arguments: dict, client_id: str):
    if not _is_pro() and _rate_limited(client_id):
        return {
            "error": {
                "code": -32000,
                "message": "Rate limit exceeded. Upgrade to Pro or supply PROL_AGENTPAY_DEMO.",
            }
        }
    if name != "diff_text":
        return {"error": {"code": -32601, "message": f"Unknown tool: {name}"}}

    text1 = arguments.get("text1", "")
    text2 = arguments.get("text2", "")
    mode = arguments.get("mode", "line")
    fmt = arguments.get("format", "unified")

    if mode == "line":
        lines = _diff_lines(text1, text2)
    elif mode == "word":
        lines = _diff_words(text1, text2)
    elif mode == "char":
        lines = _diff_chars(text1, text2)
    else:
        return {"error": {"code": -32602, "message": f"Invalid mode: {mode}"}}

    result = "\n".join(lines) or "No differences found."
    if fmt == "json":
        payload = {
            "mode": mode,
            "same": result == "No differences found.",
            "diff": result.splitlines(),
            "lengths": {"text1": len(text1), "text2": len(text2)},
        }
        return {"content": [{"type": "text", "text": json.dumps(payload, indent=2)}]}
    return {"content": [{"type": "text", "text": result}]}


async def _main():
    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    loop = asyncio.get_event_loop()
    await loop.connect_read_pipe(lambda: protocol, sys.stdin)
    w_transport, w_protocol = await loop.connect_write_pipe(
        asyncio.streams.FlowControlMixin, sys.stdout
    )
    writer = asyncio.StreamWriter(w_transport, w_protocol, reader, loop)

    client_id = os.environ.get("MCP_CLIENT_ID", "anonymous")

    while True:
        line = await reader.readline()
        if not line:
            break
        try:
            msg = json.loads(line)
            if msg.get("jsonrpc") != "2.0":
                continue
            req_id = msg.get("id")
            method = msg.get("method")
            response = {"jsonrpc": "2.0", "id": req_id}

            if method == "initialize":
                response["result"] = {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "diffmaster", "version": "1.0.0"},
                }
            elif method == "tools/list":
                response["result"] = {"tools": TOOLS}
            elif method == "tools/call":
                params = msg.get("params", {})
                res = _handle_tool_call(params.get("name"), params.get("arguments", {}), client_id)
                response["result"] = res
            else:
                response["error"] = {"code": -32601, "message": f"Method not found: {method}"}
        except Exception as exc:
            response = {
                "jsonrpc": "2.0",
                "id": msg.get("id") if "msg" in locals() else None,
                "error": {"code": -32603, "message": str(exc)},
            }

        writer.write((json.dumps(response) + "\n").encode())
        await writer.drain()


if __name__ == "__main__":
    asyncio.run(_main())
