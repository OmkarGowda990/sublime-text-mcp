"""
SublimeMCPBridge - A Sublime Text 4 plugin that exposes editor state and control
over a local HTTP server so the sublime-mcp-server Docker container can interact
with it via JSON-RPC.

Installation:
  1. In Sublime Text: Preferences > Browse Packages...
  2. Create a folder named "SublimeMCPBridge"
  3. Copy this file into that folder as "sublime_mcp_bridge.py"
  4. Create a ".python-version" file in the same folder containing just: 3.8
  5. Restart Sublime Text

The plugin starts an HTTP server on localhost:6124 (configurable via settings).
"""

import sublime  # type: ignore
import sublime_plugin  # type: ignore
import json
import threading
import logging
from http.server import HTTPServer, BaseHTTPRequestHandler
from io import BytesIO

logger = logging.getLogger("sublime-mcp-bridge")

# --- Settings ---
PORT = 6124
HOST = "127.0.0.1"
BRIDGE_VERSION = "1.0.0"

_server_thread = None
_httpd = None


# ── JSON-RPC dispatcher ────────────────────────────────────────────────────────

def dispatch(method, params):
    """Route a JSON-RPC method to the appropriate handler."""
    handlers = {
        "sublime/ping": handle_ping,
        "sublime/getInfo": handle_get_info,
        "sublime/getActiveFileContent": handle_get_active_file_content,
        "sublime/getActiveFileInfo": handle_get_active_file_info,
        "sublime/getSelection": handle_get_selection,
        "sublime/getCursorPosition": handle_get_cursor_position,
        "sublime/listOpenFiles": handle_list_open_files,
        "sublime/getUnsavedBuffers": handle_get_unsaved_buffers,
        "sublime/replaceSelection": handle_replace_selection,
        "sublime/insertAtCursor": handle_insert_at_cursor,
        "sublime/replaceFileContent": handle_replace_file_content,
        "sublime/findInFile": handle_find_in_file,
        "sublime/getLineContent": handle_get_line_content,
        "sublime/getLineRange": handle_get_line_range,
        "sublime/gotoLine": handle_goto_line,
        "sublime/openFile": handle_open_file,
        "sublime/saveFile": handle_save_file,
        "sublime/getSyntax": handle_get_syntax,
        "sublime/setSyntax": handle_set_syntax,
        "sublime/getProjectFolders": handle_get_project_folders,
        "sublime/runBuild": handle_run_build,
        "sublime/getSettings": handle_get_settings,
        "sublime/setSetting": handle_set_setting,
    }
    handler = handlers.get(method)
    if handler is None:
        raise ValueError(f"Unknown method: {method}")
    return handler(params)


# ── Handlers ──────────────────────────────────────────────────────────────────

def handle_ping(params):
    return {"status": "ok", "version": BRIDGE_VERSION}


def handle_get_info(params):
    return {
        "version": sublime.version(),
        "platform": sublime.platform(),
        "arch": sublime.arch(),
        "channel": sublime.channel(),
        "packages_path": sublime.packages_path(),
    }


def _active_view():
    window = sublime.active_window()
    if window is None:
        raise RuntimeError("No active window")
    view = window.active_view()
    if view is None:
        raise RuntimeError("No active view")
    return view


def handle_get_active_file_content(params):
    view = _active_view()
    region = sublime.Region(0, view.size())
    content = view.substr(region)
    return {
        "content": content,
        "file_name": view.file_name() or "",
        "line_count": view.rowcol(view.size())[0] + 1,
    }


def handle_get_active_file_info(params):
    view = _active_view()
    row, col = view.rowcol(view.sel()[0].begin()) if view.sel() else (0, 0)
    syntax_path = view.settings().get("syntax", "")
    syntax_name = syntax_path.split("/")[-1].replace(".sublime-syntax", "").replace(".tmLanguage", "") if syntax_path else "Plain Text"
    return {
        "file_name": view.file_name() or "",
        "syntax": syntax_name,
        "encoding": view.encoding(),
        "line_count": view.rowcol(view.size())[0] + 1,
        "is_dirty": view.is_dirty(),
        "is_read_only": view.is_read_only(),
        "cursor_row": row,
        "cursor_col": col,
        "view_id": view.id(),
    }


def handle_get_selection(params):
    view = _active_view()
    selections = []
    for region in view.sel():
        text = view.substr(region)
        row_start, col_start = view.rowcol(region.begin())
        row_end, col_end = view.rowcol(region.end())
        selections.append({
            "text": text,
            "begin": region.begin(),
            "end": region.end(),
            "row_start": row_start,
            "col_start": col_start,
            "row_end": row_end,
            "col_end": col_end,
        })
    return {"selections": selections}


def handle_get_cursor_position(params):
    view = _active_view()
    sel = view.sel()
    point = sel[0].begin() if sel else 0
    row, col = view.rowcol(point)
    return {"row": row, "col": col, "point": point}


def handle_list_open_files(params):
    window = sublime.active_window()
    if not window:
        return {"files": []}
    active_view_id = window.active_view().id() if window.active_view() else None
    files = []
    for view in window.views():
        files.append({
            "view_id": view.id(),
            "file_name": view.file_name() or "",
            "is_dirty": view.is_dirty(),
            "is_active": view.id() == active_view_id,
        })
    return {"files": files}


def handle_get_unsaved_buffers(params):
    window = sublime.active_window()
    if not window:
        return {"buffers": []}
    buffers = []
    for view in window.views():
        if not view.file_name():
            syntax_path = view.settings().get("syntax", "")
            syntax_name = syntax_path.split("/")[-1].replace(".sublime-syntax", "").replace(".tmLanguage", "") if syntax_path else "Plain Text"
            buffers.append({
                "id": view.id(),
                "syntax": syntax_name,
                "line_count": view.rowcol(view.size())[0] + 1,
                "is_dirty": view.is_dirty(),
            })
    return {"buffers": buffers}


def _run_in_main(fn):
    """Run fn on the Sublime main thread and block until complete."""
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


def handle_replace_selection(params):
    text = params.get("text", "")

    def do_replace():
        view = _active_view()
        old_total = sum(r.size() for r in view.sel())
        view.run_command("mcp_replace_selection", {"text": text})
        return old_total

    chars_replaced = _run_in_main(do_replace)
    return {"chars_replaced": chars_replaced}


def handle_insert_at_cursor(params):
    text = params.get("text", "")

    def do_insert():
        view = _active_view()
        view.run_command("insert", {"characters": text})

    _run_in_main(do_insert)
    return {"inserted": len(text)}


def handle_replace_file_content(params):
    content = params.get("content", "")

    def do_replace():
        view = _active_view()
        view.run_command("mcp_replace_all_content", {"content": content})
        return view.rowcol(view.size())[0] + 1

    line_count = _run_in_main(do_replace)
    return {"line_count": line_count}


def handle_find_in_file(params):
    pattern = params.get("pattern", "")
    use_regex = params.get("use_regex", False)
    case_sensitive = params.get("case_sensitive", False)

    view = _active_view()
    flags = sublime.LITERAL if not use_regex else 0
    if not case_sensitive:
        flags |= sublime.IGNORECASE

    regions = view.find_all(pattern, flags)
    matches = []
    for region in regions:
        row, col_start = view.rowcol(region.begin())
        _, col_end = view.rowcol(region.end())
        matches.append({
            "row": row,
            "col_start": col_start,
            "col_end": col_end,
            "begin": region.begin(),
            "end": region.end(),
            "text": view.substr(view.line(region.begin())),
        })
    return {"matches": matches, "count": len(matches)}


def handle_get_line_content(params):
    line_num = params.get("line", 0)
    view = _active_view()
    total = view.rowcol(view.size())[0] + 1
    point = view.text_point(line_num, 0)
    region = view.line(point)
    return {
        "content": view.substr(region),
        "total_lines": total,
    }


def handle_get_line_range(params):
    start = params.get("start", 0)
    end = params.get("end", 0)
    view = _active_view()
    total = view.rowcol(view.size())[0] + 1
    start_point = view.text_point(start, 0)
    end_point = view.text_point(min(end, total - 1), 0)
    end_region = view.line(end_point)
    region = sublime.Region(view.line(start_point).begin(), end_region.end())
    return {
        "content": view.substr(region),
        "total_lines": total,
    }


def handle_goto_line(params):
    line_num = params.get("line", 0)

    def do_goto():
        view = _active_view()
        point = view.text_point(line_num, 0)
        view.sel().clear()
        view.sel().add(sublime.Region(point))
        view.show(point)

    _run_in_main(do_goto)
    return {"line": line_num}


def handle_open_file(params):
    path = params.get("path", "")

    def do_open():
        window = sublime.active_window()
        view = window.open_file(path)
        return view.file_name() or path

    file_name = _run_in_main(do_open)
    return {"file_name": file_name}


def handle_save_file(params):
    def do_save():
        view = _active_view()
        view.run_command("save")
        return view.file_name() or ""

    file_name = _run_in_main(do_save)
    return {"file_name": file_name}


def handle_get_syntax(params):
    view = _active_view()
    syntax_path = view.settings().get("syntax", "")
    syntax_name = syntax_path.split("/")[-1].replace(".sublime-syntax", "").replace(".tmLanguage", "") if syntax_path else "Plain Text"
    return {"syntax": syntax_name, "syntax_path": syntax_path}


def handle_set_syntax(params):
    syntax_name = params.get("syntax", "")

    def do_set():
        view = _active_view()
        # Try to find the syntax file
        syntax_file = f"Packages/{syntax_name}/{syntax_name}.sublime-syntax"
        view.assign_syntax(syntax_file)
        return view.settings().get("syntax", "")

    applied = _run_in_main(do_set)
    return {"syntax": applied}


def handle_get_project_folders(params):
    window = sublime.active_window()
    if not window:
        return {"folders": []}
    return {"folders": window.folders()}


def handle_run_build(params):
    def do_build():
        window = sublime.active_window()
        window.run_command("build")

    _run_in_main(do_build)
    return {"status": "build_triggered"}


COMMON_SETTINGS = [
    "tab_size", "translate_tabs_to_spaces", "font_size", "font_face",
    "word_wrap", "trim_trailing_white_space_on_save", "ensure_newline_at_eof_on_save",
    "auto_indent", "detect_indentation", "rulers", "spell_check", "color_scheme",
    "theme", "line_numbers", "gutter", "fold_buttons", "highlight_line",
]


def handle_get_settings(params):
    key = params.get("key", "")
    view = _active_view()
    settings = view.settings()
    if key:
        return {"key": key, "value": settings.get(key)}
    common = {k: settings.get(k) for k in COMMON_SETTINGS if settings.has(k)}
    return {"settings": common}


def handle_set_setting(params):
    key = params.get("key", "")
    value = params.get("value")

    def do_set():
        view = _active_view()
        view.settings().set(key, value)

    _run_in_main(do_set)
    return {"key": key, "value": value}


# ── HTTP server ────────────────────────────────────────────────────────────────

class MCPHandler(BaseHTTPRequestHandler):

    def log_message(self, format, *args):
        pass  # suppress default logging

    def do_POST(self):
        if self.path != "/mcp":
            self.send_response(404)
            self.end_headers()
            return

        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)

        try:
            rpc = json.loads(body)
        except json.JSONDecodeError as e:
            self._respond(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(e)}})
            return

        rpc_id = rpc.get("id", 1)
        method = rpc.get("method", "")
        params = rpc.get("params", {})

        # Handle MCP initialize handshake
        if method == "initialize":
            self._respond(200, {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "serverInfo": {"name": "sublime_mcp_bridge", "version": BRIDGE_VERSION}
                }
            })
            return

        try:
            result = dispatch(method, params)
            self._respond(200, {"jsonrpc": "2.0", "id": rpc_id, "result": result})
        except Exception as e:
            logger.error(f"Bridge error for {method}: {e}")
            self._respond(200, {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "error": {"code": -32000, "message": str(e)}
            })

    def _respond(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


# ── Sublime Text commands ──────────────────────────────────────────────────────

class McpReplaceSelectionCommand(sublime_plugin.TextCommand):
    def run(self, edit, text=""):
        for region in reversed(list(self.view.sel())):
            self.view.replace(edit, region, text)


class McpReplaceAllContentCommand(sublime_plugin.TextCommand):
    def run(self, edit, content=""):
        entire = sublime.Region(0, self.view.size())
        self.view.replace(edit, entire, content)


# ── Plugin lifecycle ───────────────────────────────────────────────────────────

def plugin_loaded():
    global _httpd, _server_thread

    def run_server():
        global _httpd
        try:
            _httpd = HTTPServer((HOST, PORT), MCPHandler)
            sublime.status_message(f"SublimeMCPBridge: Listening on {HOST}:{PORT}")
            _httpd.serve_forever()
        except Exception as e:
            sublime.error_message(f"SublimeMCPBridge failed to start: {e}")

    _server_thread = threading.Thread(target=run_server, daemon=True)
    _server_thread.start()
    print(f"SublimeMCPBridge: HTTP bridge started on {HOST}:{PORT}")


def plugin_unloaded():
    global _httpd
    if _httpd:
        _httpd.shutdown()
        _httpd = None
    print("SublimeMCPBridge: HTTP bridge stopped")
