#!/usr/bin/env python3
"""
MCP Builder — CLI wizard that scaffolds a Model Context Protocol (MCP) server project.

Generates a fully-wired MCP server in Python or TypeScript/Node.js with tools,
resources, and prompts you define interactively.

Usage:
    python mcp_builder.py                     # interactive wizard
    python mcp_builder.py --output ./my-mcp   # write to custom directory
    python mcp_builder.py --lang python       # skip language question
"""

import argparse
import json
import os
import sys
import textwrap
from pathlib import Path

# ─── helpers ────────────────────────────────────────────────────────────────

def ask(prompt: str, default: str = "", required: bool = False) -> str:
    suffix = f" [{default}]" if default else (" (required)" if required else "")
    while True:
        value = input(f"{prompt}{suffix}: ").strip()
        if not value and default:
            return default
        if not value and required:
            print("  This field is required.")
            continue
        return value

def ask_choice(prompt: str, choices: list, default_idx: int = 0) -> str:
    print(f"\n{prompt}")
    for i, c in enumerate(choices, 1):
        marker = " (default)" if i - 1 == default_idx else ""
        print(f"  {i}. {c}{marker}")
    while True:
        raw = input(f"Choice [{default_idx + 1}]: ").strip()
        if not raw:
            return choices[default_idx]
        try:
            idx = int(raw) - 1
            if 0 <= idx < len(choices):
                return choices[idx]
        except ValueError:
            pass
        print("  Invalid choice.")

def section(title: str):
    print(f"\n{'─' * 60}\n{title}\n{'─' * 60}")

PARAM_TYPES = ["string", "number", "boolean", "array", "object"]


def collect_tools() -> list[dict]:
    tools = []
    section("Define MCP Tools")
    print("  Tools are callable functions exposed to AI models.")
    while True:
        idx = len(tools) + 1
        print(f"\n--- Tool {idx} ---")
        name = ask(f"Tool name (snake_case, blank to finish)")
        if not name:
            break
        description = ask("Description", required=True)
        params = []
        print("  Parameters (blank name to finish):")
        while True:
            pname = ask("  Param name")
            if not pname:
                break
            ptype = ask_choice(f"  Type of '{pname}'", PARAM_TYPES)
            pdesc = ask(f"  Description of '{pname}'")
            preq = ask("  Required? [y/N]", default="n").lower() == "y"
            params.append({"name": pname, "type": ptype, "description": pdesc, "required": preq})
        tools.append({"name": name, "description": description, "params": params})
    return tools


def collect_resources() -> list[dict]:
    resources = []
    section("Define MCP Resources (optional)")
    print("  Resources are read-only data sources (files, URIs, etc.). Blank to skip.")
    while True:
        idx = len(resources) + 1
        name = ask(f"Resource name (blank to skip)")
        if not name:
            break
        uri = ask("URI template (e.g. file:///data/{id})", required=True)
        description = ask("Description")
        mime = ask("MIME type", default="text/plain")
        resources.append({"name": name, "uri": uri, "description": description, "mime": mime})
    return resources


def collect_prompts() -> list[dict]:
    prompts = []
    section("Define MCP Prompts (optional)")
    print("  Prompts are reusable message templates. Blank to skip.")
    while True:
        idx = len(prompts) + 1
        name = ask(f"Prompt name (blank to skip)")
        if not name:
            break
        description = ask("Description")
        template = ask("Template text (use {variable} placeholders)", required=True)
        prompts.append({"name": name, "description": description, "template": template})
    return prompts


# ─── Python codegen ──────────────────────────────────────────────────────────

def _py_param_schema(param: dict) -> str:
    t = param["type"]
    type_map = {
        "string": "str",
        "number": "float",
        "boolean": "bool",
        "array": "list",
        "object": "dict",
    }
    return type_map.get(t, "Any")


def gen_python_server(data: dict) -> dict[str, str]:
    name = data["name"]
    tools = data["tools"]
    resources = data["resources"]
    prompts = data["prompts"]

    tool_registrations = []
    tool_handlers = []

    for tool in tools:
        params_typed = []
        args_dict_entries = []
        for p in tool["params"]:
            py_type = _py_param_schema(p)
            opt = "" if p["required"] else " = None"
            params_typed.append(f"    {p['name']}: {py_type}{opt}")
            args_dict_entries.append(f'        "{p["name"]}": {p["name"]}')

        param_block = (",\n".join(params_typed) + ",") if params_typed else ""
        args_block = "{\n" + ",\n".join(args_dict_entries) + "\n    }" if args_dict_entries else "{}"

        tool_registrations.append(f"""\
    @server.tool(
        name="{tool['name']}",
        description="{tool['description']}",
    )
    async def {tool['name']}(
{param_block}
    ) -> str:
        # TODO: implement {tool['name']}
        args = {args_block}
        return f"Called {tool['name']} with {{args}}"
""")

    resource_registrations = []
    for res in resources:
        resource_registrations.append(f"""\
    @server.resource("{res['uri']}", name="{res['name']}", description="{res['description']}", mime_type="{res['mime']}")
    async def resource_{res['name'].replace('-', '_')}(uri: str) -> str:
        # TODO: return resource content for {res['name']}
        return "Resource content for " + uri
""")

    prompt_registrations = []
    for prompt in prompts:
        prompt_registrations.append(f"""\
    @server.prompt(name="{prompt['name']}", description="{prompt['description']}")
    async def prompt_{prompt['name'].replace('-', '_')}(**kwargs) -> str:
        template = {json.dumps(prompt['template'])}
        return template.format(**kwargs)
""")

    all_registrations = "\n".join(tool_registrations + resource_registrations + prompt_registrations)

    server_py = f"""\
#!/usr/bin/env python3
\"\"\"
{name} MCP Server
Generated by mcp_builder.py
\"\"\"

import asyncio
from mcp.server import Server
from mcp.server.stdio import stdio_server

server = Server("{name}")

{all_registrations}

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())
"""

    pyproject_toml = f"""\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "{name}"
version = "0.1.0"
description = "{data['description']}"
requires-python = ">=3.11"
dependencies = [
    "mcp>=1.0.0",
]

[project.scripts]
{name} = "{name.replace('-', '_')}.server:main"
"""

    readme = f"""\
# {name}

{data['description']}

## Tools

{chr(10).join(f"- **{t['name']}** — {t['description']}" for t in tools) or "_No tools defined_"}

## Resources

{chr(10).join(f"- **{r['name']}** (`{r['uri']}`) — {r['description']}" for r in resources) or "_No resources defined_"}

## Prompts

{chr(10).join(f"- **{p['name']}** — {p['description']}" for p in prompts) or "_No prompts defined_"}

## Setup

```bash
pip install -e .
```

## Claude Code config (`~/.claude/settings.json`)

```json
{{
  "mcpServers": {{
    "{name}": {{
      "command": "python",
      "args": ["{name.replace('-', '_')}/server.py"]
    }}
  }}
}}
```
"""

    module = name.replace("-", "_")
    return {
        f"{module}/__init__.py": "",
        f"{module}/server.py": server_py,
        "pyproject.toml": pyproject_toml,
        "README.md": readme,
    }


# ─── TypeScript codegen ───────────────────────────────────────────────────────

def _ts_param_type(param: dict) -> str:
    t = param["type"]
    return {"string": "string", "number": "number", "boolean": "boolean",
            "array": "unknown[]", "object": "Record<string, unknown>"}.get(t, "unknown")


def gen_typescript_server(data: dict) -> dict[str, str]:
    name = data["name"]
    tools = data["tools"]
    resources = data["resources"]
    prompts = data["prompts"]

    tool_defs = []
    tool_handlers = []

    for tool in tools:
        props = {}
        required_params = []
        for p in tool["params"]:
            props[p["name"]] = {
                "type": p["type"],
                "description": p["description"],
            }
            if p["required"]:
                required_params.append(p["name"])

        schema = {
            "type": "object",
            "properties": props,
        }
        if required_params:
            schema["required"] = required_params

        tool_defs.append(f"""\
  {{
    name: "{tool['name']}",
    description: "{tool['description']}",
    inputSchema: {json.dumps(schema, indent=4)},
  }},""")

        args_destructure = ", ".join(p["name"] for p in tool["params"])
        tool_handlers.append(f"""\
    if (name === "{tool['name']}") {{
      const {{ {args_destructure} }} = args as any;
      // TODO: implement {tool['name']}
      return {{ content: [{{ type: "text", text: `Called {tool['name']}` }}] }};
    }}""")

    tools_array = "\n".join(tool_defs)
    handlers_block = "\n".join(tool_handlers) if tool_handlers else '    throw new Error(`Unknown tool: ${name}`);'

    resource_defs = []
    resource_handlers = []
    for res in resources:
        resource_defs.append(f"""\
  {{ uri: "{res['uri']}", name: "{res['name']}", description: "{res['description']}", mimeType: "{res['mime']}" }},""")
        resource_handlers.append(f"""\
    if (uri === "{res['uri']}") {{
      // TODO: return resource content for {res['name']}
      return {{ contents: [{{ uri, mimeType: "{res['mime']}", text: "resource content" }}] }};
    }}""")

    resources_array = "\n".join(resource_defs)
    resource_handlers_block = "\n".join(resource_handlers) if resource_handlers else '    throw new Error(`Unknown resource: ${uri}`);'

    index_ts = f"""\
import {{ Server }} from "@modelcontextprotocol/sdk/server/index.js";
import {{ StdioServerTransport }} from "@modelcontextprotocol/sdk/server/stdio.js";
import {{
  CallToolRequestSchema,
  ListToolsRequestSchema,
  ListResourcesRequestSchema,
  ReadResourceRequestSchema,
}} from "@modelcontextprotocol/sdk/types.js";

const server = new Server(
  {{ name: "{name}", version: "0.1.0" }},
  {{ capabilities: {{ tools: {{}}, resources: {{}} }} }}
);

server.setRequestHandler(ListToolsRequestSchema, async () => {{
  return {{
    tools: [
{tools_array}
    ],
  }};
}});

server.setRequestHandler(CallToolRequestSchema, async (request) => {{
  const {{ name, arguments: args = {{}} }} = request.params;
{handlers_block}
  throw new Error(`Unknown tool: ${{name}}`);
}});

server.setRequestHandler(ListResourcesRequestSchema, async () => {{
  return {{
    resources: [
{resources_array}
    ],
  }};
}});

server.setRequestHandler(ReadResourceRequestSchema, async (request) => {{
  const {{ uri }} = request.params;
{resource_handlers_block}
  throw new Error(`Unknown resource: ${{uri}}`);
}});

const transport = new StdioServerTransport();
await server.connect(transport);
"""

    package_json = json.dumps({
        "name": name,
        "version": "0.1.0",
        "description": data["description"],
        "type": "module",
        "main": "build/index.js",
        "scripts": {
            "build": "tsc",
            "start": "node build/index.js",
            "dev": "ts-node --esm src/index.ts",
        },
        "dependencies": {
            "@modelcontextprotocol/sdk": "^1.0.0",
        },
        "devDependencies": {
            "typescript": "^5.0.0",
            "@types/node": "^20.0.0",
            "ts-node": "^10.0.0",
        },
    }, indent=2)

    tsconfig = json.dumps({
        "compilerOptions": {
            "target": "ES2022",
            "module": "Node16",
            "moduleResolution": "Node16",
            "outDir": "./build",
            "rootDir": "./src",
            "strict": True,
            "skipLibCheck": True,
        },
        "include": ["src/**/*"],
        "exclude": ["node_modules", "build"],
    }, indent=2)

    readme = f"""\
# {name}

{data['description']}

## Tools

{chr(10).join(f"- **{t['name']}** — {t['description']}" for t in tools) or "_No tools defined_"}

## Setup

```bash
npm install
npm run build
```

## Claude Code config (`~/.claude/settings.json`)

```json
{{
  "mcpServers": {{
    "{name}": {{
      "command": "node",
      "args": ["build/index.js"]
    }}
  }}
}}
```
"""

    return {
        "src/index.ts": index_ts,
        "package.json": package_json,
        "tsconfig.json": tsconfig,
        "README.md": readme,
    }


# ─── write files ─────────────────────────────────────────────────────────────

def write_project(output_dir: Path, files: dict[str, str]):
    for rel_path, content in files.items():
        full = output_dir / rel_path
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(content)
        print(f"  wrote {rel_path}")


# ─── main ────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Scaffold an MCP server project")
    parser.add_argument("--output", help="Output directory")
    parser.add_argument("--lang", choices=["python", "typescript"], help="Language")
    args = parser.parse_args()

    print("\n╔══════════════════════════════════════╗")
    print("║      Claude Code MCP Builder         ║")
    print("╚══════════════════════════════════════╝\n")

    try:
        section("Step 1: Project Identity")
        name = ask("Project name (kebab-case)", required=True).lower().replace(" ", "-")
        description = ask("One-line description", required=True)

        lang = args.lang or ask_choice(
            "Language / runtime",
            ["python", "typescript"],
        )

        tools = collect_tools()
        resources = collect_resources()
        prompts = collect_prompts()

        section("Step 9: Output directory")
        default_out = f"./{name}-mcp"
        raw_out = args.output or ask("Output directory", default=default_out)
        output_dir = Path(raw_out)

    except KeyboardInterrupt:
        print("\n\nAborted.")
        sys.exit(1)

    data = {
        "name": name,
        "description": description,
        "lang": lang,
        "tools": tools,
        "resources": resources,
        "prompts": prompts,
    }

    files = gen_python_server(data) if lang == "python" else gen_typescript_server(data)

    section("Files to be created")
    for f in files:
        print(f"  {f}")

    confirm = input("\nCreate project? [Y/n]: ").strip().lower()
    if confirm and confirm != "y":
        print("Cancelled.")
        sys.exit(0)

    write_project(output_dir, files)

    print(f"\n✓ MCP server scaffolded at: {output_dir.resolve()}")
    print("\nNext steps:")
    if lang == "python":
        print("  pip install -e .")
        print("  python -m " + name.replace("-", "_") + ".server")
    else:
        print("  npm install")
        print("  npm run build")
        print("  node build/index.js")
    print("\nAdd to ~/.claude/settings.json under 'mcpServers' — see README.md")

if __name__ == "__main__":
    main()
