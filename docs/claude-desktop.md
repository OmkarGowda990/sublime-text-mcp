# Claude Desktop

Use this guide to connect Claude Desktop to Sublime Text 4 through `sublime-text-mcp`.

## Find Your Config File

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`
- Linux: `~/.config/Claude/claude_desktop_config.json`

Create the file if it does not exist.

## Config To Add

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

If you already have other MCP servers configured, add only the `sublime-text` entry inside your existing `mcpServers` object.

## Linux Variant

On Linux, Docker may not resolve `host.docker.internal` by default. Add the host gateway mapping:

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

Restart Claude Desktop, then look for the hammer icon. Try:

```text
What file is open in Sublime Text?
```

If the bridge plugin is installed and Sublime Text is running, Claude should be able to call the Sublime Text tools.

## Example Prompts

- "What file is currently open in Sublime Text?"
- "Read the active file and summarize what it does"
- "Find all TODO comments in the current file"
- "Refactor the selected function to use a list comprehension"
- "Go to line 87 in Sublime Text"
- "What syntax/language is the active file?"
- "Set word wrap to true"
- "Save the current file"
