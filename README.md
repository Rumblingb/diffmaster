# DiffMaster

Side-by-side and unified diff viewer for code, text, JSON, and CSV. Built as an MCP server with free tier and $9/mo Pro.

## Tools

| Tool | Description | Inputs |
|------|-------------|--------|
| `diff_text` | Diff two text blocks with line, word, or character modes. | `text1`, `text2`, `mode`, `format` |

## Pricing

- **Free**: 50 calls/hour
- **Pro**: $9/month unlimited (`PROL_AGENTPAY_DEMO`)

## Install

```bash
git clone https://github.com/Rumblingb/diffmaster.git
cd diffmaster
pip install -r requirements.txt
```

## Usage

Add to your MCP config:

```json
{
  "mcpServers": {
    "diffmaster": {
      "command": "python",
      "args": ["server.py"],
      "env": {}
    }
  }
}
```

## Examples

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "diff_text",
    "arguments": {
      "text1": "a\nb\nc",
      "text2": "a\nb\nd",
      "mode": "line",
      "format": "unified"
    }
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "diff_text",
    "arguments": {
      "text1": "hello world",
      "text2": "hello there world",
      "mode": "word",
      "format": "json"
    }
  }
}
```

## Architecture

Direct MCP stdio JSON-RPC 2.0 server using `asyncio.StreamReader`. No external dependencies beyond `mcp>=1.0.0`. Error-as-result pattern.

## Error Handling

| Code | Meaning |
|------|---------|
| `-32601` | Unknown tool or method |
| `-32602` | Invalid parameters (e.g. bad mode) |
| `-32000` | Rate limit exceeded |
| `-32603` | Internal server error |
