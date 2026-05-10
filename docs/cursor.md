# Cursor

Use this guide to connect Cursor to Sublime Text 4 through `sublime-text-mcp`.

## Global Config

Global config lives at `~/.cursor/mcp.json` and is available in all projects:

```json
{
  "mcpServers": {
    "sublime-text": {
      "command": "docker",
      "args": [
        "run", "-i", "--rm",
        "-e", "SUBLIME_BRIDGE_URL=http://host.docker.internal:6124",
        "sublime-mcp-server:latest"
      ]
    }
  }
}
```

## Project Config

Project config lives at `.cursor/mcp.json` in the project root and is scoped to one project. Use the same JSON:

```json
{
  "mcpServers": {
    "sublime-text": {
      "command": "docker",
      "args": [
        "run", "-i", "--rm",
        "-e", "SUBLIME_BRIDGE_URL=http://host.docker.internal:6124",
        "sublime-mcp-server:latest"
      ]
    }
  }
}
```

## Linux Variant

On Linux, add the host gateway mapping:

```json
{
  "mcpServers": {
    "sublime-text": {
      "command": "docker",
      "args": [
        "run", "-i", "--rm",
        "--add-host=host.docker.internal:host-gateway",
        "-e", "SUBLIME_BRIDGE_URL=http://host.docker.internal:6124",
        "sublime-mcp-server:latest"
      ]
    }
  }
}
```

## Verification

Open Cursor settings, go to Tools & MCP, and look for `sublime-text` with a green dot.

## Note On Tool Limits

Cursor degrades past roughly 40 active tools across all servers. If you have many MCP servers, toggle off tools you do not use from the Tools & MCP panel.
