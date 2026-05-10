# Contributing

Thanks for helping improve `sublime-text-mcp`. This project is intentionally small: one Sublime Text bridge plugin, one MCP server, and focused docs for the clients people actually use.

## Report Bugs

Open a bug report using the template at `.github/ISSUE_TEMPLATE/bug_report.md`.

Please include:

- Your OS
- Sublime Text version/build
- Docker version
- MCP client and version
- The bridge ping output
- Relevant logs from the client, Docker, or Sublime Text console

## Suggest Features

Open a feature request using `.github/ISSUE_TEMPLATE/feature_request.md`.

Good feature requests explain the workflow, the exact editor behavior needed, and whether the change maps to a new JSON-RPC method.

## Development Setup

Clone the repository:

```bash
git clone https://github.com/OmkarGowda990/sublime-text-mcp.git
cd sublime-text-mcp
```

Install the bridge plugin in dev mode by symlinking it into your Sublime Text Packages directory.

macOS:

```bash
ln -s "$PWD/SublimeMCPBridge" "$HOME/Library/Application Support/Sublime Text/Packages/SublimeMCPBridge"
```

Linux:

```bash
ln -s "$PWD/SublimeMCPBridge" "$HOME/.config/sublime-text/Packages/SublimeMCPBridge"
```

Windows PowerShell:

```powershell
New-Item -ItemType SymbolicLink `
  -Path "$env:APPDATA\Sublime Text\Packages\SublimeMCPBridge" `
  -Target "$PWD\SublimeMCPBridge"
```

Run the MCP server locally without Docker:

```bash
cd sublime-mcp-server
pip install -r requirements.txt
SUBLIME_BRIDGE_URL=http://127.0.0.1:6124 python sublime_server.py
```

Test the MCP server protocol directly:

```bash
echo '{"jsonrpc":"2.0","method":"tools/list","id":1}' | python sublime_server.py
```

## Add A New Tool

1. Add a bridge handler in `SublimeMCPBridge/sublime_mcp_bridge.py`, then register it in the `dispatch()` method map.
2. Add a FastMCP tool in `sublime-mcp-server/sublime_server.py` that calls the bridge method and returns a formatted string.
3. Add the tool to the catalog and docs: update the README tool table and any method reference entries.

## Pull Request Checklist

- Tool docstrings are single-line docstrings.
- MCP tool parameters use empty-string defaults.
- MCP tools return strings.
- Errors are caught and returned clearly.
- The README tool table is updated.
- Bridge write operations use the main-thread pattern where needed.
- Local testing covers `tools/list` and at least one bridge call.

## Code Style

- Follow PEP 8.
- Keep code straightforward and readable.
- Avoid complex type hints.
- Do not import `Optional` or `Union`.
- Prefer small helpers over clever abstractions.
