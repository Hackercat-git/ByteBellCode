"""A tiny language server for the tests: it reports an error for every line with "BAD", completes "hel" to "hello_world",
knows one definition and one hover text. Speaks LSP over stdin/stdout."""
import json
import sys


def read():
    headers = b""
    while not headers.endswith(b"\r\n\r\n"):
        ch = sys.stdin.buffer.read(1)
        if not ch:
            return None
        headers += ch
    size = int([h for h in headers.split(b"\r\n") if h.lower().startswith(b"content-length")][0].split(b":")[1])
    return json.loads(sys.stdin.buffer.read(size).decode("utf-8"))


def send(message):
    body = json.dumps(message).encode("utf-8")
    sys.stdout.buffer.write(b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
    sys.stdout.buffer.flush()


docs = {}


def diagnose(uri):
    items = []
    for n, line in enumerate(docs.get(uri, "").split("\n")):
        col = line.find("BAD")
        if col >= 0:
            items.append({"range": {"start": {"line": n, "character": col}, "end": {"line": n, "character": col + 3}},
                          "severity": 1, "message": "BAD is not allowed"})
    send({"jsonrpc": "2.0", "method": "textDocument/publishDiagnostics", "params": {"uri": uri, "diagnostics": items}})


while True:
    msg = read()
    if msg is None:
        break
    method, mid = msg.get("method"), msg.get("id")
    params = msg.get("params") or {}
    if method == "initialize":
        send({"jsonrpc": "2.0", "id": mid, "result": {"capabilities": {"textDocumentSync": 1}}})
        send({"jsonrpc": "2.0", "id": 900, "method": "workspace/configuration", "params": {"items": [{}, {}]}})
    elif method == "textDocument/didOpen":
        doc = params["textDocument"]
        docs[doc["uri"]] = doc["text"]
        diagnose(doc["uri"])
    elif method == "textDocument/didChange":
        docs[params["textDocument"]["uri"]] = params["contentChanges"][-1]["text"]
        diagnose(params["textDocument"]["uri"])
    elif method == "textDocument/completion":
        send({"jsonrpc": "2.0", "id": mid, "result": {"items": [
            {"label": "hello_world", "detail": "def hello_world()"},
            {"label": "help_me", "insertText": "help_me(${1:x})", "insertTextFormat": 2},
            {"label": "other"}]}})
    elif method == "textDocument/definition":
        send({"jsonrpc": "2.0", "id": mid, "result": [{"uri": params["textDocument"]["uri"],
                                                      "range": {"start": {"line": 0, "character": 4}, "end": {"line": 0, "character": 9}}}]})
    elif method == "textDocument/hover":
        send({"jsonrpc": "2.0", "id": mid, "result": {"contents": {"kind": "markdown", "value": "```python\ndef f()\n```"}}})
    elif method == "textDocument/rename":
        uri = params["textDocument"]["uri"]
        send({"jsonrpc": "2.0", "id": mid, "result": {"changes": {uri: [
            {"range": {"start": {"line": 0, "character": 4}, "end": {"line": 0, "character": 15}}, "newText": params["newName"]}]}}})
    elif method == "textDocument/codeAction":
        uri = params["textDocument"]["uri"]
        send({"jsonrpc": "2.0", "id": mid, "result": [
            {"title": "Remove BAD", "kind": "quickfix", "edit": {"changes": {uri: [
                {"range": {"start": {"line": 1, "character": 4}, "end": {"line": 1, "character": 7}}, "newText": "pass"}]}}},
            {"title": "Server command", "command": {"command": "x", "title": "x"}}]})
    elif method == "shutdown":
        send({"jsonrpc": "2.0", "id": mid, "result": None})
    elif method == "exit":
        break
