# Architecture

`sublime-text-mcp` is a two-part bridge that gives MCP clients controlled access to Sublime Text 4.

## Why A Bridge Is Needed

Sublime Text does not expose an HTTP API natively. Its Python API is available only inside the editor process, from plugins running in Sublime's embedded Python runtime. External tools cannot directly call `sublime.active_window()`, inspect a view, replace a selection, or trigger a build.

The bridge plugin solves that boundary problem. It runs inside Sublime Text, where the Sublime Python API is available, and exposes a local JSON-RPC endpoint on `127.0.0.1:6124`.

## The Two-Part Design

The system is split into two responsibilities:

| Component | Role |
|---|---|
| `SublimeMCPBridge` | Sublime Text plugin. Starts a local HTTP server, dispatches JSON-RPC methods, calls Sublime's Python API, and returns structured JSON results. |
| `sublime-mcp-server` | FastMCP stdio server. Runs in Docker, exposes MCP tools to Claude Desktop, Claude Code, Cursor, or another MCP client, and relays each tool call to the bridge over HTTP. |

This keeps editor-specific code inside Sublime Text and MCP-specific code inside the containerized server.

## Thread Model

The bridge plugin starts an `HTTPServer` in a daemon thread during `plugin_loaded()`. This prevents the server from blocking Sublime Text's UI thread.

Read operations can safely gather information from the active view, current selections, open files, settings, and project folders. Write operations need more care: editor mutations such as replacing text, inserting at the cursor, saving, changing syntax, opening files, and running builds should execute on Sublime's main thread.

The bridge uses `_run_in_main()` for those operations:

```python
def _run_in_main(fn):
    result_holder = [None]
    error_holder = [None]
    done = threading.Event()

    def main_thread_fn():
        try:
            result_holder[0] = fn()
        except Exception as e:
            error_holder[0] = e
        finally:
            done.set()

    sublime.set_timeout(main_thread_fn, 0)
    done.wait(timeout=10)
    if error_holder[0]:
        raise error_holder[0]
    return result_holder[0]
```

The HTTP handler thread posts the callable with `sublime.set_timeout()`, waits for completion, and then returns the JSON-RPC response.

## Transport

There are two transports:

| Segment | Transport | Why |
|---|---|---|
| MCP client to `sublime-mcp-server` | MCP over stdio | Claude Desktop, Claude Code, and Cursor commonly launch local MCP servers as stdio subprocesses. Docker runs the server with `-i` so stdio remains attached. |
| `sublime-mcp-server` to `SublimeMCPBridge` | JSON-RPC 2.0 over HTTP | Sublime Text can host a local HTTP server in a plugin, and HTTP is simple to call from the Docker container. |

The bridge listens on `127.0.0.1:6124` on the host. From Docker Desktop on macOS and Windows, the container reaches that host loopback service through `host.docker.internal`. On Linux, Docker may need an explicit host gateway entry.

## JSON-RPC Method Reference

| Method | Params | Returns |
|---|---|---|
| `sublime/ping` | — | `{status, version}` |
| `sublime/getInfo` | — | `{version, platform, arch, channel, packages_path}` |
| `sublime/getActiveFileContent` | — | `{content, file_name, line_count}` |
| `sublime/getActiveFileInfo` | — | `{file_name, syntax, encoding, line_count, is_dirty, is_read_only, cursor_row, cursor_col, view_id}` |
| `sublime/getSelection` | — | `{selections: [{text, begin, end, row_start, col_start, row_end, col_end}]}` |
| `sublime/getCursorPosition` | — | `{row, col, point}` |
| `sublime/listOpenFiles` | — | `{files: [{view_id, file_name, is_dirty, is_active}]}` |
| `sublime/getUnsavedBuffers` | — | `{buffers: [{id, syntax, line_count, is_dirty}]}` |
| `sublime/replaceSelection` | `{text}` | `{chars_replaced}` |
| `sublime/insertAtCursor` | `{text}` | `{inserted}` |
| `sublime/replaceFileContent` | `{content}` | `{line_count}` |
| `sublime/findInFile` | `{pattern, use_regex, case_sensitive}` | `{matches: [{row, col_start, col_end, begin, end, text}], count}` |
| `sublime/getLineContent` | `{line}` | `{content, total_lines}` |
| `sublime/getLineRange` | `{start, end}` | `{content, total_lines}` |
| `sublime/gotoLine` | `{line}` | `{line}` |
| `sublime/openFile` | `{path}` | `{file_name}` |
| `sublime/saveFile` | — | `{file_name}` |
| `sublime/getSyntax` | — | `{syntax, syntax_path}` |
| `sublime/setSyntax` | `{syntax}` | `{syntax}` |
| `sublime/getProjectFolders` | — | `{folders: [...]}` |
| `sublime/runBuild` | — | `{status}` |
| `sublime/getSettings` | `{key?}` | `{value}` or `{settings: {...}}` |
| `sublime/setSetting` | `{key, value}` | `{key, value}` |

## MCP Tool Rules

The MCP server uses FastMCP and exposes editor actions as Python functions decorated with `@mcp.tool()`.

All tool parameters default to `""`. This keeps tool schemas simple and avoids client/runtime issues around nullable parameters. Tools parse strings into booleans, integers, or JSON values only after validating the input.

All tools return strings. This gives clients readable results and predictable errors without asking the MCP client to render structured JSON.

Tool docstrings are single-line docstrings. Some MCP client/gateway combinations are sensitive to multiline tool descriptions, so each public tool keeps a concise one-line description.

## Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `SUBLIME_BRIDGE_URL` | `http://host.docker.internal:6124` | URL the MCP server uses to reach the Sublime Text bridge plugin from inside Docker. |

## Linux Note

On Linux, `host.docker.internal` may not resolve automatically. Add this Docker argument:

```bash
--add-host=host.docker.internal:host-gateway
```

Then keep `SUBLIME_BRIDGE_URL=http://host.docker.internal:6124`.
