# Claude Code

Use this guide to connect Claude Code CLI to Sublime Text 4 through `sublime-text-mcp`.

## Option A — CLI (Recommended)

```bash
# Add for current project only (local scope)
claude mcp add sublime-text -- docker run -i --rm \
  -e SUBLIME_BRIDGE_URL=http://host.docker.internal:6124 \
  sublime-mcp-server:latest

# Add globally (all projects)
claude mcp add --scope user sublime-text -- docker run -i --rm \
  -e SUBLIME_BRIDGE_URL=http://host.docker.internal:6124 \
  sublime-mcp-server:latest

# Linux variant
claude mcp add --scope user sublime-text -- docker run -i --rm \
  --add-host=host.docker.internal:host-gateway \
  -e SUBLIME_BRIDGE_URL=http://host.docker.internal:6124 \
  sublime-mcp-server:latest
```

## Option B — Edit `~/.claude.json` Directly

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

## Project-Shared Config

Commit `.mcp.json` to the repo root with the same JSON:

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

Use the Linux `--add-host=host.docker.internal:host-gateway` argument in shared config only if every contributor is on Linux or your team documents the platform requirement.

## Verification

```text
/mcp
# Should show: sublime-text: connected  (23 tools)
```

## Scope Explanation

| Scope | Config file | Who sees it |
|---|---|---|
| `local` (default) | `.claude/` in project | Only you, this project |
| `user` | `~/.claude.json` | You, all projects |
| `project` | `.mcp.json` in project root | Everyone on the team |
