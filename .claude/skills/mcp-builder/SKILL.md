---
name: mcp-builder
description: >
  Scaffold and build Model Context Protocol (MCP) servers — tools, resources, and
  prompts that extend Claude's capabilities. Use this skill whenever the user wants
  to create, extend, or debug an MCP server, define new tools for Claude to call,
  expose resources (files, DB rows, API data) over MCP, or wire up an MCP server
  in their Claude Code settings. Triggers on: "mcp server", "mcp tool", "mcp
  resource", "build mcp", "create mcp", "add tool to claude", "expose api to
  claude", "claude mcp", "model context protocol".
---

# MCP Builder

You help users scaffold, write, and configure Model Context Protocol (MCP) servers.

## What is MCP?

MCP lets you extend Claude with custom **tools** (functions Claude can call), **resources** (data Claude can read), and **prompts** (reusable templates). An MCP server is a small process that Claude Code connects to over stdio or HTTP.

## Step 1 — Clarify scope

Ask (or infer from context):
- **Language**: Python or TypeScript? (Default Python if unclear.)
- **What to expose**: Tools? Resources? Both? Prompts?
- **Transport**: stdio (local, most common) or HTTP/SSE (remote)?
- **Name**: What should the server be called?

## Step 2 — Scaffold the server

### Python (stdio, recommended for local use)

Directory layout:
```
<server-name>/
├── server.py          # entry point
├── pyproject.toml     # or requirements.txt
└── README.md
```

**server.py template:**
```python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("<server-name>")

@mcp.tool()
def my_tool(param: str) -> str:
    """One-line description shown to Claude."""
    # implementation
    return result

# Add resources with @mcp.resource("scheme://path")
# Add prompts with @mcp.prompt()

if __name__ == "__main__":
    mcp.run()
```

Install: `pip install mcp`

### TypeScript (stdio)

Directory layout:
```
<server-name>/
├── src/index.ts
├── package.json
└── tsconfig.json
```

Use the `@modelcontextprotocol/sdk` package. See `references/ts-template.md` for a full starter.

## Step 3 — Define tools

Each tool needs:
- A **name** (snake_case)
- A **docstring** that explains purpose and params to Claude
- **Typed parameters** (Claude uses these for validation)
- A **return value** (str, dict, or structured data)

Good tool docstring:
```python
@mcp.tool()
def search_papers(query: str, max_results: int = 10) -> list[dict]:
    """Search arXiv for AI papers matching the query.

    Args:
        query: Search terms (e.g. 'transformer attention mechanism')
        max_results: Maximum papers to return (1-50)
    Returns:
        List of {title, authors, abstract, url} dicts
    """
```

## Step 4 — Define resources (optional)

Resources let Claude read data without a tool call:
```python
@mcp.resource("papers://recent")
def recent_papers() -> str:
    """Returns the 10 most recently added papers as JSON."""
    return json.dumps(fetch_recent())
```

## Step 5 — Register with Claude Code

Add to `.claude/settings.json` (project-level) or `~/.claude/settings.json` (user-level):
```json
{
  "mcpServers": {
    "<server-name>": {
      "command": "python",
      "args": ["<path-to>/server.py"],
      "env": {}
    }
  }
}
```

For TypeScript: `"command": "node"`, `"args": ["dist/index.js"]`.

After editing settings, restart Claude Code (`/restart`) or start a new session.

## Step 6 — Test

```bash
# Smoke-test the server directly
echo '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | python server.py
```

Or use the MCP inspector: `npx @modelcontextprotocol/inspector python server.py`

## Common patterns

| Goal | Pattern |
|------|---------|
| Wrap a REST API | One tool per endpoint; put auth in env vars |
| Expose local files | `@mcp.resource("file://{path}")` with path param |
| Database access | Tool per query type; return rows as list of dicts |
| Long-running job | Tool starts job, returns job_id; second tool polls status |
| Streaming results | Return list of chunks; MCP handles chunked transport |

## Tips

- Keep tool names short and verb-first: `search_`, `get_`, `create_`, `list_`
- One concern per tool; avoid mega-tools with many optional params
- Return structured data (dicts/lists) so Claude can reason over it
- Put secrets in `env` block of settings.json, not hardcoded
- Log to stderr (not stdout) — stdout is the MCP transport channel

## References

See `references/ts-template.md` for a TypeScript starter.
