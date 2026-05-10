#!/usr/bin/env python3
"""
Sublime Text MCP Server - Control Sublime Text via Claude through a local HTTP bridge plugin.
"""
import os
import sys
import json
import logging
import httpx
from mcp.server.fastmcp import FastMCP

# Configure logging to stderr
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger("sublime-mcp-server")

# Initialize MCP server
mcp = FastMCP("sublime-text")

# Configuration - the Sublime plugin runs a local HTTP server on this port
SUBLIME_BRIDGE_URL = os.environ.get("SUBLIME_BRIDGE_URL", "http://host.docker.internal:6124")


# === UTILITY FUNCTIONS ===

async def call_bridge(method: str, params: dict = None) -> dict:
    """Send a JSON-RPC request to the Sublime Text bridge plugin."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params or {}
    }
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(
            f"{SUBLIME_BRIDGE_URL}/mcp",
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        response.raise_for_status()
        data = response.json()
        if "error" in data:
            raise RuntimeError(data["error"].get("message", "Unknown bridge error"))
        return data.get("result", {})


def fmt_file_info(info: dict) -> str:
    """Format a file/view info dict into a readable string."""
    lines = []
    if info.get("file_name"):
        lines.append(f"📄 File: {info['file_name']}")
    if info.get("syntax"):
        lines.append(f"🔤 Syntax: {info['syntax']}")
    if info.get("encoding"):
        lines.append(f"🔡 Encoding: {info['encoding']}")
    if info.get("line_count") is not None:
        lines.append(f"📏 Lines: {info['line_count']}")
    if info.get("is_dirty") is not None:
        lines.append(f"✏️  Unsaved changes: {'Yes' if info['is_dirty'] else 'No'}")
    if info.get("is_read_only") is not None:
        lines.append(f"🔒 Read-only: {'Yes' if info['is_read_only'] else 'No'}")
    return "\n".join(lines) if lines else str(info)


# === MCP TOOLS ===

@mcp.tool()
async def get_active_file_content() -> str:
    """Get the full text content of the currently active file in Sublime Text."""
    logger.info("Executing get_active_file_content")
    try:
        result = await call_bridge("sublime/getActiveFileContent")
        content = result.get("content", "")
        file_name = result.get("file_name", "untitled")
        line_count = result.get("line_count", 0)
        return f"📄 File: {file_name} ({line_count} lines)\n\n{content}"
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def get_active_file_info() -> str:
    """Get metadata about the currently active file (name, syntax, encoding, line count, dirty state)."""
    logger.info("Executing get_active_file_info")
    try:
        result = await call_bridge("sublime/getActiveFileInfo")
        return f"✅ Active file info:\n{fmt_file_info(result)}"
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def get_selection() -> str:
    """Get the currently selected text in Sublime Text."""
    logger.info("Executing get_selection")
    try:
        result = await call_bridge("sublime/getSelection")
        selections = result.get("selections", [])
        if not selections:
            return "⚠️ No text is currently selected."
        parts = []
        for i, sel in enumerate(selections, 1):
            text = sel.get("text", "")
            begin = sel.get("begin", 0)
            end = sel.get("end", 0)
            parts.append(f"Selection {i} (chars {begin}–{end}):\n{text}")
        return "✅ Selected text:\n\n" + "\n\n---\n\n".join(parts)
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def get_cursor_position() -> str:
    """Get the current cursor row and column position in Sublime Text."""
    logger.info("Executing get_cursor_position")
    try:
        result = await call_bridge("sublime/getCursorPosition")
        row = result.get("row", 0) + 1  # 0-indexed → 1-indexed
        col = result.get("col", 0) + 1
        return f"✅ Cursor position: Line {row}, Column {col}"
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def list_open_files() -> str:
    """List all files currently open in Sublime Text across all views."""
    logger.info("Executing list_open_files")
    try:
        result = await call_bridge("sublime/listOpenFiles")
        files = result.get("files", [])
        if not files:
            return "⚠️ No files are currently open."
        lines = [f"✅ Open files ({len(files)} total):"]
        for i, f in enumerate(files, 1):
            name = f.get("file_name") or "(untitled)"
            dirty = " [unsaved]" if f.get("is_dirty") else ""
            active = " ← active" if f.get("is_active") else ""
            lines.append(f"  {i}. {name}{dirty}{active}")
        return "\n".join(lines)
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def replace_selection(new_text: str = "") -> str:
    """Replace the currently selected text in Sublime Text with new_text."""
    logger.info(f"Executing replace_selection")
    if not new_text and new_text != "":
        return "❌ Error: new_text parameter is required"
    try:
        result = await call_bridge("sublime/replaceSelection", {"text": new_text})
        chars = result.get("chars_replaced", 0)
        return f"✅ Replaced selection with {len(new_text)} characters (was {chars} characters)."
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def insert_at_cursor(text: str = "") -> str:
    """Insert text at the current cursor position in Sublime Text."""
    logger.info("Executing insert_at_cursor")
    if not text:
        return "❌ Error: text parameter is required"
    try:
        await call_bridge("sublime/insertAtCursor", {"text": text})
        return f"✅ Inserted {len(text)} characters at cursor position."
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def replace_file_content(new_content: str = "") -> str:
    """Replace the entire content of the currently active file with new_content."""
    logger.info("Executing replace_file_content")
    if not new_content:
        return "❌ Error: new_content parameter is required"
    try:
        result = await call_bridge("sublime/replaceFileContent", {"content": new_content})
        line_count = result.get("line_count", 0)
        return f"✅ Replaced entire file content. New file has {line_count} lines."
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def find_in_file(pattern: str = "", use_regex: str = "false", case_sensitive: str = "false") -> str:
    """Search for a pattern in the active file and return all matches with line numbers."""
    logger.info(f"Executing find_in_file: pattern={pattern}")
    if not pattern.strip():
        return "❌ Error: pattern is required"
    try:
        result = await call_bridge("sublime/findInFile", {
            "pattern": pattern,
            "use_regex": use_regex.lower() == "true",
            "case_sensitive": case_sensitive.lower() == "true"
        })
        matches = result.get("matches", [])
        if not matches:
            return f"🔍 No matches found for: {pattern}"
        lines = [f"🔍 Found {len(matches)} match(es) for '{pattern}':"]
        for m in matches:
            row = m.get("row", 0) + 1
            col_start = m.get("col_start", 0) + 1
            text = m.get("text", "")
            lines.append(f"  Line {row}, Col {col_start}: {text.strip()}")
        return "\n".join(lines)
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def get_line_content(line_number: str = "") -> str:
    """Get the content of a specific line number (1-indexed) from the active file."""
    logger.info(f"Executing get_line_content: line={line_number}")
    if not line_number.strip():
        return "❌ Error: line_number is required"
    try:
        line_int = int(line_number)
        if line_int < 1:
            return "❌ Error: line_number must be >= 1"
        result = await call_bridge("sublime/getLineContent", {"line": line_int - 1})
        content = result.get("content", "")
        total = result.get("total_lines", 0)
        return f"✅ Line {line_int} (of {total}):\n{content}"
    except ValueError:
        return f"❌ Error: line_number must be an integer, got: {line_number}"
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def get_line_range(start_line: str = "", end_line: str = "") -> str:
    """Get the content of a range of lines (1-indexed, inclusive) from the active file."""
    logger.info(f"Executing get_line_range: {start_line}-{end_line}")
    if not start_line.strip() or not end_line.strip():
        return "❌ Error: start_line and end_line are required"
    try:
        start = int(start_line)
        end = int(end_line)
        if start < 1 or end < start:
            return "❌ Error: start_line must be >= 1 and end_line must be >= start_line"
        result = await call_bridge("sublime/getLineRange", {"start": start - 1, "end": end - 1})
        content = result.get("content", "")
        total = result.get("total_lines", 0)
        return f"✅ Lines {start}–{end} (file has {total} total lines):\n\n{content}"
    except ValueError:
        return "❌ Error: start_line and end_line must be integers"
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def goto_line(line_number: str = "") -> str:
    """Move the cursor to a specific line number in the active file."""
    logger.info(f"Executing goto_line: {line_number}")
    if not line_number.strip():
        return "❌ Error: line_number is required"
    try:
        line_int = int(line_number)
        if line_int < 1:
            return "❌ Error: line_number must be >= 1"
        await call_bridge("sublime/gotoLine", {"line": line_int - 1})
        return f"✅ Cursor moved to line {line_int}."
    except ValueError:
        return f"❌ Error: line_number must be an integer, got: {line_number}"
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def open_file(file_path: str = "") -> str:
    """Open a file in Sublime Text by its absolute path."""
    logger.info(f"Executing open_file: {file_path}")
    if not file_path.strip():
        return "❌ Error: file_path is required"
    try:
        result = await call_bridge("sublime/openFile", {"path": file_path})
        name = result.get("file_name", file_path)
        return f"✅ Opened file: {name}"
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def save_active_file() -> str:
    """Save the currently active file in Sublime Text."""
    logger.info("Executing save_active_file")
    try:
        result = await call_bridge("sublime/saveFile")
        name = result.get("file_name", "untitled")
        return f"✅ Saved file: {name}"
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def get_syntax() -> str:
    """Get the current syntax (language) of the active file."""
    logger.info("Executing get_syntax")
    try:
        result = await call_bridge("sublime/getSyntax")
        syntax = result.get("syntax", "Unknown")
        return f"✅ Current syntax: {syntax}"
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def set_syntax(syntax_name: str = "") -> str:
    """Set the syntax (language) for the active file, e.g. 'Python', 'JavaScript', 'Markdown'."""
    logger.info(f"Executing set_syntax: {syntax_name}")
    if not syntax_name.strip():
        return "❌ Error: syntax_name is required"
    try:
        result = await call_bridge("sublime/setSyntax", {"syntax": syntax_name})
        applied = result.get("syntax", syntax_name)
        return f"✅ Syntax set to: {applied}"
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def get_project_folders() -> str:
    """List all folders in the current Sublime Text project/workspace."""
    logger.info("Executing get_project_folders")
    try:
        result = await call_bridge("sublime/getProjectFolders")
        folders = result.get("folders", [])
        if not folders:
            return "⚠️ No project folders are open."
        lines = [f"📁 Project folders ({len(folders)}):"]
        for i, f in enumerate(folders, 1):
            lines.append(f"  {i}. {f}")
        return "\n".join(lines)
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def run_build() -> str:
    """Trigger the default build system in Sublime Text (equivalent to Ctrl+B)."""
    logger.info("Executing run_build")
    try:
        await call_bridge("sublime/runBuild")
        return "✅ Build triggered. Check the Sublime Text build output panel for results."
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def get_settings(setting_key: str = "") -> str:
    """Get a Sublime Text preference value by key, or list common settings if key is empty."""
    logger.info(f"Executing get_settings: {setting_key}")
    try:
        result = await call_bridge("sublime/getSettings", {"key": setting_key.strip()})
        if setting_key.strip():
            value = result.get("value")
            return f"✅ Setting '{setting_key}': {json.dumps(value)}"
        else:
            settings = result.get("settings", {})
            lines = ["✅ Common Sublime Text settings:"]
            for k, v in settings.items():
                lines.append(f"  {k}: {json.dumps(v)}")
            return "\n".join(lines)
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def set_setting(setting_key: str = "", setting_value: str = "") -> str:
    """Set a Sublime Text preference value. setting_value is parsed as JSON (use true/false/numbers/strings)."""
    logger.info(f"Executing set_setting: {setting_key}={setting_value}")
    if not setting_key.strip():
        return "❌ Error: setting_key is required"
    if not setting_value.strip():
        return "❌ Error: setting_value is required"
    try:
        parsed_value = json.loads(setting_value)
        await call_bridge("sublime/setSetting", {"key": setting_key, "value": parsed_value})
        return f"✅ Set '{setting_key}' to {setting_value}"
    except json.JSONDecodeError:
        await call_bridge("sublime/setSetting", {"key": setting_key, "value": setting_value})
        return f"✅ Set '{setting_key}' to \"{setting_value}\""
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def get_unsaved_buffers() -> str:
    """List all unsaved buffers (new files not yet saved to disk) in Sublime Text."""
    logger.info("Executing get_unsaved_buffers")
    try:
        result = await call_bridge("sublime/getUnsavedBuffers")
        buffers = result.get("buffers", [])
        if not buffers:
            return "✅ No unsaved buffers found."
        lines = [f"📋 Unsaved buffers ({len(buffers)}):"]
        for i, b in enumerate(buffers, 1):
            bid = b.get("id", i)
            syntax = b.get("syntax", "Unknown")
            line_count = b.get("line_count", 0)
            lines.append(f"  {i}. Buffer #{bid} — {syntax}, {line_count} lines")
        return "\n".join(lines)
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def get_sublime_info() -> str:
    """Get Sublime Text version, platform, and architecture information."""
    logger.info("Executing get_sublime_info")
    try:
        result = await call_bridge("sublime/getInfo")
        lines = ["✅ Sublime Text info:"]
        for k, v in result.items():
            lines.append(f"  {k}: {v}")
        return "\n".join(lines)
    except Exception as e:
        logger.error(f"Error: {e}")
        return f"❌ Error: {str(e)}"


@mcp.tool()
async def check_connection() -> str:
    """Check if the Sublime Text bridge plugin is running and reachable."""
    logger.info("Executing check_connection")
    try:
        result = await call_bridge("sublime/ping")
        status = result.get("status", "ok")
        version = result.get("version", "unknown")
        return f"✅ Sublime Text bridge is connected. Status: {status}, Bridge version: {version}"
    except Exception as e:
        logger.error(f"Connection failed: {e}")
        return f"❌ Cannot reach Sublime Text bridge at {SUBLIME_BRIDGE_URL}. Make sure the SublimeMCPBridge plugin is installed and Sublime Text is running. Error: {str(e)}"


# === SERVER STARTUP ===

if __name__ == "__main__":
    logger.info("Starting Sublime Text MCP server...")
    logger.info(f"Connecting to Sublime bridge at: {SUBLIME_BRIDGE_URL}")

    try:
        mcp.run(transport='stdio')
    except Exception as e:
        logger.error(f"Server error: {e}", exc_info=True)
        sys.exit(1)
