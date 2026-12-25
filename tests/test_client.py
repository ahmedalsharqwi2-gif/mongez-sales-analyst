#!/usr/bin/env python3
"""Speak real MCP to the server over stdio, exactly like a client does.

Usage: python3 tests/test_client.py <file> [ar|en|both]
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "..", "server", "mongez_mcp.py")


class Client:
    def __init__(self):
        self.p = subprocess.Popen([sys.executable, SERVER], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        self.next_id = 0

    def send(self, method, params=None, notify=False):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        if not notify:
            self.next_id += 1
            msg["id"] = self.next_id
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()
        if notify:
            return None
        line = self.p.stdout.readline()
        return json.loads(line)

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=5)
        return self.p.stderr.read()


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "sample_sales_ar.csv")
    lang = sys.argv[2] if len(sys.argv) > 2 else "both"
    c = Client()
    init = c.send("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "test-client", "version": "0"}})
    print("== initialize ==")
    print(json.dumps(init["result"], ensure_ascii=False, indent=1)[:600])
    c.send("notifications/initialized", {}, notify=True)

    tools = c.send("tools/list")
    names = [t["name"] for t in tools["result"]["tools"]]
    print("\n== tools/list ==")
    print(names, "count=%d" % len(names))
    print("schema keys:", sorted(tools["result"]["tools"][0]["inputSchema"]["properties"]))

    print("\n== ping ==", c.send("ping")["result"])

    res = c.send("tools/call", {"name": "analyze_sales_file",
                                "arguments": {"file_path": os.path.abspath(path), "language": lang}})
    if "error" in res:
        print("ERROR", res["error"])
        return 1
    out = res["result"]
    print("\n== tools/call isError ==", out.get("isError"))
    print(out["content"][0]["text"])
    sc = out.get("structuredContent", {})
    print("\n== structuredContent keys ==", sorted(sc.keys()))
    print("totals:", json.dumps(sc.get("totals"), ensure_ascii=False))
    print("plan actions:", sc.get("weekly_plan", {}).get("count"))

    bad = c.send("tools/call", {"name": "analyze_sales_file", "arguments": {"file_path": "/nope/missing.csv"}})
    print("\n== missing file handling ==", bad["result"]["isError"], bad["result"]["content"][0]["text"][:90])
    unknown = c.send("tools/call", {"name": "does_not_exist", "arguments": {}})
    print("== unknown tool ==", unknown.get("error"))
    print("\n== server stderr ==\n" + c.close())
    return 0


if __name__ == "__main__":
    sys.exit(main())
