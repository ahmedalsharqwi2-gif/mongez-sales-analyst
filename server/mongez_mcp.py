#!/usr/bin/env python3
"""Mongez Sales Analyst — a stdio MCP server exposing one tool: analyze_sales_file.

Protocol: MCP (Model Context Protocol) over stdio, newline-delimited JSON-RPC 2.0.
Runs entirely on the user's machine: stdlib only, no network, no paid API, no telemetry.
"""
import base64
import json
import os
import sys
import tempfile
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mongez_analysis import analyze          # noqa: E402
from mongez_report import render_report      # noqa: E402

SERVER_NAME = "mongez-sales-analyst"
SERVER_VERSION = "1.0.0"
PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
MAX_BYTES = 50 * 1024 * 1024

TOOL = {
    "name": "analyze_sales_file",
    "title": "Mongez sales analysis (منجز)",
    "description": (
        "Analyze a shop's sales file (Excel .xlsx or .csv) and return a full analysis, a written report "
        "and a weekly action plan, in Arabic and/or English. Handles Arabic or English column headers, "
        "Arabic-Indic digits, dd/mm/yyyy dates and currency symbols. Detects revenue, units, top products, "
        "slow movers, 7-day trend, best/weakest weekday, concentration, margin and returns when present. "
        "Runs locally, no upload and no API key. Use when someone wants to know how their sales are doing, "
        "what sold best, why revenue moved, or what to do next week (تحليل مبيعات، تقرير مبيعات، خطة أسبوعية)."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Absolute or workspace-relative path to the sales file (.xlsx, .xlsm, .csv, .tsv).",
            },
            "file_base64": {
                "type": "string",
                "description": "Base64 of the file bytes, for clients that cannot pass a path. Needs filename.",
            },
            "filename": {
                "type": "string",
                "description": "File name including extension, used with file_base64.",
            },
            "language": {
                "type": "string",
                "enum": ["ar", "en", "both"],
                "default": "both",
                "description": "Report language. Default both (Arabic first, then English).",
            },
            "top_n": {
                "type": "integer",
                "minimum": 3,
                "maximum": 20,
                "default": 5,
                "description": "How many top products and slow movers to list.",
            },
            "save_report_to": {
                "type": "string",
                "description": "Optional path to also write the Markdown report to.",
            },
        },
        "anyOf": [{"required": ["file_path"]}, {"required": ["file_base64"]}],
        "additionalProperties": False,
    },
    "annotations": {
        "title": "Mongez sales analysis (منجز)",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
}

INSTRUCTIONS = (
    "This plugin turns a shop's raw sales export into a decision: analysis, report, weekly plan. "
    "Call analyze_sales_file with the file the user points at. Show the returned Markdown report to the user "
    "and offer to act on the weekly plan. All numbers come from the user's own file; never invent figures."
)


def log(msg):
    sys.stderr.write("[%s] %s\n" % (SERVER_NAME, msg))
    sys.stderr.flush()


def _resolve(path):
    p = os.path.expanduser(os.path.expandvars(path.strip().strip('"')))
    if not os.path.isabs(p):
        p = os.path.abspath(p)
    return p


def run_tool(args):
    language = args.get("language") or "both"
    if language not in ("ar", "en", "both"):
        language = "both"
    try:
        top_n = int(args.get("top_n") or 5)
    except (TypeError, ValueError):
        top_n = 5
    top_n = max(3, min(20, top_n))

    tmp_path = None
    try:
        if args.get("file_path"):
            path = _resolve(args["file_path"])
            if not os.path.isfile(path):
                return _error("FILE_NOT_FOUND: no file at %s" % path)
            if os.path.getsize(path) > MAX_BYTES:
                return _error("FILE_TOO_LARGE: over 50 MB")
        elif args.get("file_base64"):
            name = args.get("filename") or "sales.xlsx"
            ext = os.path.splitext(name)[1].lower() or ".xlsx"
            data = base64.b64decode(args["file_base64"], validate=False)
            if len(data) > MAX_BYTES:
                return _error("FILE_TOO_LARGE: over 50 MB")
            fd, tmp_path = tempfile.mkstemp(suffix=ext, prefix="mongez-")
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            path = tmp_path
        else:
            return _error("NO_FILE: pass file_path (or file_base64 with filename)")

        result = analyze(path, language=language, top_n=top_n)
        result["file"]["name"] = os.path.basename(args.get("filename") or path)
        report = render_report(result, language)

        save_to = args.get("save_report_to")
        if save_to:
            try:
                with open(_resolve(save_to), "w", encoding="utf-8") as f:
                    f.write(report)
                result["report_saved_to"] = _resolve(save_to)
            except OSError as exc:
                result.setdefault("warnings", []).append("could not save report: %s" % exc)

        return {
            "content": [{"type": "text", "text": report}],
            "structuredContent": result,
            "isError": False,
        }
    except ValueError as exc:
        code = str(exc)
        hints = {
            "UNSUPPORTED_XLS": "Legacy .xls is not supported - save the file as .xlsx or .csv and retry.",
            "EMPTY_FILE": "The file has no rows.",
            "NO_AMOUNT_COLUMN": "No money column found. Need a total/amount column, or quantity + unit price.",
            "NO_PRODUCT_COLUMN": "No product/item column found.",
            "NO_USABLE_ROWS": "No usable sale rows after parsing - check that amounts are numbers.",
        }
        return _error("%s. %s" % (code, hints.get(code, "")))
    except Exception as exc:  # never crash the server on a bad file
        log(traceback.format_exc())
        return _error("ANALYSIS_FAILED: %s" % exc)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _error(message):
    return {"content": [{"type": "text", "text": "Mongez analysis error: %s" % message}], "isError": True}


def handle(msg):
    """Return a response dict, or None for notifications."""
    if not isinstance(msg, dict):
        return _err(None, -32600, "Invalid Request")
    method = msg.get("method")
    mid = msg.get("id")
    params = msg.get("params") or {}
    if method is None:
        return None  # a response from the client; nothing to do
    if mid is None:
        return None  # notification: initialized, cancelled, ...
    if method == "initialize":
        asked = params.get("protocolVersion")
        version = asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
        return _ok(mid, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "instructions": INSTRUCTIONS,
        })
    if method == "ping":
        return _ok(mid, {})
    if method == "tools/list":
        return _ok(mid, {"tools": [TOOL]})
    if method == "tools/call":
        name = params.get("name")
        if name != TOOL["name"]:
            return _err(mid, -32602, "Unknown tool: %s" % name)
        return _ok(mid, run_tool(params.get("arguments") or {}))
    if method in ("resources/list", "prompts/list"):
        key = method.split("/")[0]
        return _ok(mid, {key: []})
    return _err(mid, -32601, "Method not found: %s" % method)


def _ok(mid, result):
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def _err(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def main():
    log("ready (v%s, stdio)" % SERVER_VERSION)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            sys.stdout.write(json.dumps(_err(None, -32700, "Parse error")) + "\n")
            sys.stdout.flush()
            continue
        try:
            resp = handle(msg)
        except Exception as exc:
            log(traceback.format_exc())
            resp = _err(msg.get("id") if isinstance(msg, dict) else None, -32603, "Internal error: %s" % exc)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
