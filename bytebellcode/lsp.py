"""Language server client (LSP): real code intelligence from a tool you installed yourself.

When a language server is on this computer (pyright, pylsp, typescript-language-server, gopls, rust-analyzer, clangd...),
the editor shows its errors and warnings while you type, completes names (Ctrl+Space), jumps to definitions (F12) and
shows what a name is (Ctrl+I). Without a server nothing changes: the editor falls back to its own word completion.
Everything stays on this computer."""
import atexit
import json
import re
import shutil
import weakref
from pathlib import Path
from urllib.parse import unquote, urlparse

from PyQt6.QtCore import QObject, QProcess, QTimer, pyqtSignal
from PyQt6.QtGui import QTextCursor

# language (as named by highlight.py) -> language id for the server, and the commands that start a server (first found wins)
LANGUAGE_IDS = {"python": "python", "javascript": "javascript", "go": "go", "rust": "rust", "c": "c", "java": "java",
                "php": "php", "ruby": "ruby", "lua": "lua", "bash": "shellscript"}
SERVERS = {
    "python": [["pyright-langserver", "--stdio"], ["basedpyright-langserver", "--stdio"], ["pylsp"], ["jedi-language-server"],
               ["ruff", "server"]],
    "javascript": [["typescript-language-server", "--stdio"]],
    "go": [["gopls"]],
    "rust": [["rust-analyzer"]],
    "c": [["clangd"]],
    "java": [["jdtls"]],
    "php": [["intelephense", "--stdio"]],
    "ruby": [["solargraph", "stdio"]],
    "lua": [["lua-language-server"]],
    "bash": [["bash-language-server", "start"]],
}
SEVERITY = {1: "error", 2: "warning", 3: "info", 4: "hint"}


def find_server(language, extra_paths=None):
    """argv of the first language server for this language that is installed, or None."""
    for argv in SERVERS.get(language, []):
        found = shutil.which(argv[0], path=extra_paths)
        if found:
            return [found] + argv[1:]
    return None


# ---- the wire format: "Content-Length: N", an empty line, then N bytes of JSON
def encode(message):
    body = json.dumps(message, separators=(",", ":")).encode("utf-8")
    return b"Content-Length: " + str(len(body)).encode("ascii") + b"\r\n\r\n" + body


class Decoder:
    """Feed it the bytes the server writes; it returns the complete messages."""
    def __init__(self):
        self.buffer = b""

    def feed(self, data):
        self.buffer += bytes(data)
        messages = []
        while True:
            end = self.buffer.find(b"\r\n\r\n")
            if end < 0:
                break
            match = re.search(rb"Content-Length:\s*(\d+)", self.buffer[:end], re.IGNORECASE)
            if not match:
                self.buffer = self.buffer[end + 4:]          # garbage header: skip it
                continue
            size, start = int(match.group(1)), end + 4
            if len(self.buffer) < start + size:
                break
            try:
                messages.append(json.loads(self.buffer[start:start + size].decode("utf-8", errors="replace")))
            except ValueError:
                pass
            self.buffer = self.buffer[start + size:]
        return messages


def path_to_uri(path):
    return Path(path).resolve().as_uri() if path else ""


def uri_to_path(uri):
    parsed = urlparse(uri)
    path = unquote(parsed.path)
    if re.match(r"^/[A-Za-z]:", path):
        path = path[1:]                                       # file:///C:/x -> C:/x
    return str(Path(path))


def plain_snippet(text):
    """Turn a snippet like "print(${1:value})$0" into the text it inserts: "print(value)"."""
    text = re.sub(r"\$\{\d+:([^}]*)\}", r"\1", text)
    text = re.sub(r"\$\{\d+\|([^,|}]*)[^}]*\}", r"\1", text)
    return re.sub(r"\$\d+|\$\{\d+\}", "", text)


def completion_items(result):
    """[(label, text to insert, detail)] from a textDocument/completion result."""
    if not result:
        return []
    items = result.get("items", []) if isinstance(result, dict) else result
    out = []
    for item in items:
        label = item.get("label", "")
        text = (item.get("textEdit") or {}).get("newText") or item.get("insertText") or label
        if item.get("insertTextFormat") == 2:
            text = plain_snippet(text)
        out.append((label.strip(), text, item.get("detail", "") or ""))
    return out


def locations(result):
    """[(path, line, column)] (0-based line and column) from a definition result."""
    if not result:
        return []
    if isinstance(result, dict):
        result = [result]
    out = []
    for loc in result:
        uri = loc.get("uri") or loc.get("targetUri")
        rng = loc.get("range") or loc.get("targetSelectionRange") or {}
        start = rng.get("start", {})
        if uri:
            out.append((uri_to_path(uri), start.get("line", 0), start.get("character", 0)))
    return out


def _utf16_to_index(line, col):
    """Python string index for a UTF-16 column (LSP counts characters outside the BMP as two)."""
    units = 0
    for i, ch in enumerate(line):
        if units >= col:
            return i
        units += 2 if ord(ch) > 0xFFFF else 1
    return len(line)


def edit_changes(edit):
    """{path: [(start_line, start_col, end_line, end_col, new_text)]} from an LSP WorkspaceEdit."""
    found = {}
    if not isinstance(edit, dict):
        return found

    def add(uri, edits):
        out = found.setdefault(uri_to_path(uri), [])
        for e in edits or []:
            r = e.get("range", {})
            s, t = r.get("start", {}), r.get("end", {})
            out.append((s.get("line", 0), s.get("character", 0), t.get("line", 0), t.get("character", 0), e.get("newText", "")))

    for uri, edits in (edit.get("changes") or {}).items():
        add(uri, edits)
    for doc in edit.get("documentChanges") or []:
        if "textDocument" in doc:
            add(doc["textDocument"].get("uri", ""), doc.get("edits"))
    return found


def apply_text_edits(text, edits):
    """The text after the edits (all positions refer to the old text; applied from the end so they stay valid)."""
    lines = text.split("\n")

    def offset(line, col):
        line = min(line, len(lines) - 1)
        return sum(len(x) + 1 for x in lines[:line]) + _utf16_to_index(lines[line], col)

    for sl, sc, el, ec, new in sorted(edits, key=lambda e: (e[0], e[1]), reverse=True):
        a, b = offset(sl, sc), offset(el, ec)
        text = text[:a] + new + text[b:]
        lines = text.split("\n")
    return text


def code_actions(result):
    """[(title, workspace edit)] for the code actions that carry an edit (commands that need the server are skipped)."""
    out = []
    for item in result or []:
        if isinstance(item, dict) and item.get("edit") and item.get("title"):
            out.append((item["title"], item["edit"]))
    return out


def hover_text(result):
    """Plain text from a hover result."""
    if not result:
        return ""
    contents = result.get("contents", "")
    parts = contents if isinstance(contents, list) else [contents]
    texts = []
    for part in parts:
        texts.append(part.get("value", "") if isinstance(part, dict) else str(part))
    text = "\n".join(t for t in texts if t)
    return re.sub(r"```\w*\n?", "", text).strip()


class Client(QObject):
    """One language server process for one language and project folder."""
    diagnostics = pyqtSignal(str, list)       # path, [{"line","col","end_line","end_col","severity","message"}]
    ready = pyqtSignal()
    stopped = pyqtSignal(str)

    def __init__(self, argv, root, language, parent=None):
        super().__init__(parent)
        self.argv, self.root, self.language = argv, str(root), language
        self.name = Path(argv[0]).stem
        self.proc = QProcess(self)
        self.decoder = Decoder()
        self.next_id = 1
        self.pending = {}
        self.queue = []
        self.is_ready = False
        self.opened = {}                          # path -> version
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.finished.connect(lambda *_: self._gone("the language server stopped"))
        self.proc.errorOccurred.connect(lambda *_: self._gone("the language server could not start"))

    def start(self):
        self.proc.setWorkingDirectory(self.root)
        self.proc.start(self.argv[0], self.argv[1:])
        caps = {"textDocument": {"synchronization": {"didSave": False}, "publishDiagnostics": {},
                                 "completion": {"completionItem": {"snippetSupport": False}},
                                 "hover": {"contentFormat": ["plaintext"]}, "definition": {}, "rename": {},
                                 "codeAction": {"codeActionLiteralSupport": {"codeActionKind": {"valueSet": ["quickfix", "refactor"]}}}},
                "workspace": {"configuration": True, "workspaceEdit": {"documentChanges": False}}}
        self._send_now({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {
            "processId": None, "rootUri": path_to_uri(self.root), "capabilities": caps,
            "workspaceFolders": [{"uri": path_to_uri(self.root), "name": Path(self.root).name}]}})
        self.pending[0] = self._initialized

    def _initialized(self, result, error):
        self.is_ready = True
        self._send_now({"jsonrpc": "2.0", "method": "initialized", "params": {}})
        for message in self.queue:
            self._send_now(message)
        self.queue = []
        self.ready.emit()

    def _send_now(self, message):
        if self.proc.state() != QProcess.ProcessState.NotRunning:
            self.proc.write(encode(message))

    def _send(self, message):
        if self.is_ready:
            self._send_now(message)
        else:
            self.queue.append(message)

    def notify(self, method, params):
        self._send({"jsonrpc": "2.0", "method": method, "params": params})

    def request(self, method, params, callback):
        rid = self.next_id
        self.next_id += 1
        self.pending[rid] = lambda result, error: callback(result if error is None else None)
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})

    def _read(self):
        for message in self.decoder.feed(self.proc.readAllStandardOutput().data()):
            self._handle(message)

    def _handle(self, message):
        if "method" in message and "id" in message:      # the server asks us something: answer politely
            params = message.get("params") or {}
            result = [None] * len(params.get("items", [])) if message["method"] == "workspace/configuration" else None
            self._send_now({"jsonrpc": "2.0", "id": message["id"], "result": result})
        elif "method" in message:
            if message["method"] == "textDocument/publishDiagnostics":
                self._diagnostics(message.get("params") or {})
        elif "id" in message:
            callback = self.pending.pop(message["id"], None)
            if callback:
                callback(message.get("result"), message.get("error"))

    def _diagnostics(self, params):
        out = []
        for d in params.get("diagnostics", []):
            rng = d.get("range", {})
            s, e = rng.get("start", {}), rng.get("end", {})
            out.append({"line": s.get("line", 0), "col": s.get("character", 0), "end_line": e.get("line", 0),
                        "end_col": e.get("character", 0), "severity": SEVERITY.get(d.get("severity", 1), "error"),
                        "message": d.get("message", "")})
        self.diagnostics.emit(uri_to_path(params.get("uri", "")), out)

    def _gone(self, why):
        if self.is_ready or self.pending:
            self.is_ready = False
            self.pending.clear()
            self.stopped.emit(why)

    # ---- documents
    def open(self, path, text):
        self.opened[path] = 1
        self.notify("textDocument/didOpen", {"textDocument": {
            "uri": path_to_uri(path), "languageId": LANGUAGE_IDS.get(self.language, self.language), "version": 1, "text": text}})

    def change(self, path, text):
        if path not in self.opened:
            return self.open(path, text)
        self.opened[path] += 1
        self.notify("textDocument/didChange", {"textDocument": {"uri": path_to_uri(path), "version": self.opened[path]},
                                               "contentChanges": [{"text": text}]})

    def close(self, path):
        if self.opened.pop(path, None) is not None:
            self.notify("textDocument/didClose", {"textDocument": {"uri": path_to_uri(path)}})

    def _at(self, path, line, col):
        return {"textDocument": {"uri": path_to_uri(path)}, "position": {"line": line, "character": col}}

    def completion(self, path, line, col, callback):
        self.request("textDocument/completion", self._at(path, line, col), lambda r: callback(completion_items(r)))

    def definition(self, path, line, col, callback):
        self.request("textDocument/definition", self._at(path, line, col), lambda r: callback(locations(r)))

    def hover(self, path, line, col, callback):
        self.request("textDocument/hover", self._at(path, line, col), lambda r: callback(hover_text(r)))

    def rename(self, path, line, col, new_name, callback):
        params = self._at(path, line, col)
        params["newName"] = new_name
        self.request("textDocument/rename", params, callback)

    def code_action(self, path, line, col, diagnostics, callback):
        pos = {"line": line, "character": col}
        self.request("textDocument/codeAction", {
            "textDocument": {"uri": path_to_uri(path)}, "range": {"start": pos, "end": pos},
            "context": {"diagnostics": diagnostics, "only": ["quickfix", "refactor"]}},
            lambda r: callback(code_actions(r)))

    def stop(self):
        """Ask the server to quit; kill it when it does not (so no process is left behind)."""
        if self.proc.state() == QProcess.ProcessState.NotRunning:
            return
        if self.is_ready:
            self._send_now({"jsonrpc": "2.0", "id": 99999, "method": "shutdown"})
            self._send_now({"jsonrpc": "2.0", "method": "exit"})
        self.is_ready = False
        self.proc.closeWriteChannel()
        if not self.proc.waitForFinished(700):
            self.proc.kill()
            self.proc.waitForFinished(700)


class Manager(QObject):
    """Starts a language server per language when the first file of that language is opened, and feeds it the editors."""
    jump = pyqtSignal(str, int, int)          # path, line, column (0-based): go to a definition
    message = pyqtSignal(str)                 # something to tell the user (rename done, nothing to rename...)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.enabled = True
        self.clients = {}                         # (language, root) -> Client
        self.editors = {}                         # path -> editor
        self.argv_override = {}                   # language -> argv (tests)
        ref = weakref.ref(self)                   # no server process may outlive the program, even without a clean close
        atexit.register(lambda: ref() is not None and ref().stop_all())

    def server_for(self, language):
        return self.argv_override.get(language) or find_server(language)

    def client_for(self, editor):
        """The running client for the file in this editor, or None."""
        if not self.enabled or not editor.path:
            return None
        for (language, _root), client in self.clients.items():
            if language == editor.language and Path(editor.path).is_relative_to(client.root) and client.proc.state() != \
                    QProcess.ProcessState.NotRunning:
                return client
        return None

    def attach(self, editor, root):
        """Tell the server about this editor's file (starts the server when needed). Returns the client or None."""
        if not self.enabled or not editor.path or not editor.language:
            return None
        client = self.client_for(editor)
        if client is None:
            argv = self.server_for(editor.language)
            if not argv:
                return None
            key = (editor.language, str(root))
            old = self.clients.get(key)
            if old is not None and old.proc.state() == QProcess.ProcessState.NotRunning:
                old.deleteLater()
            client = Client(argv, root, editor.language, self)
            client.diagnostics.connect(self._diagnostics)
            self.clients[key] = client
            client.start()
        self.editors[editor.path] = editor
        editor.lsp = self
        client.open(editor.path, editor.toPlainText())
        editor.document().contentsChanged.connect(lambda e=editor: self._schedule(e))
        return client

    def _schedule(self, editor):
        timer = getattr(editor, "_lsp_timer", None)
        if timer is None:
            timer = QTimer(editor)
            timer.setSingleShot(True)
            timer.setInterval(400)
            timer.timeout.connect(lambda e=editor: self.sync(e))
            editor._lsp_timer = timer
        timer.start()

    def sync(self, editor):
        client = self.client_for(editor)
        if client is not None and editor.path:
            client.change(editor.path, editor.toPlainText())

    def detach(self, editor):
        client = self.client_for(editor)
        if client is not None and editor.path:
            client.close(editor.path)
        self.editors.pop(editor.path, None)

    def _diagnostics(self, path, items):
        for p, editor in list(self.editors.items()):
            if str(Path(p)) == str(Path(path)):
                editor.set_diagnostics(items)

    # ---- what the editor asks for
    def complete(self, editor, callback):
        client = self.client_for(editor)
        if client is None:
            return False
        self.sync(editor)
        c = editor.textCursor()
        client.completion(editor.path, c.blockNumber(), c.positionInBlock(), callback)
        return True

    def go_to_definition(self, editor):
        client = self.client_for(editor)
        if client is None:
            return False
        c = editor.textCursor()
        client.definition(editor.path, c.blockNumber(), c.positionInBlock(),
                          lambda found: found and self.jump.emit(*found[0]))
        return True

    def hover(self, editor, callback):
        client = self.client_for(editor)
        if client is None:
            return False
        c = editor.textCursor()
        client.hover(editor.path, c.blockNumber(), c.positionInBlock(), callback)
        return True

    def rename(self, editor, new_name):
        """Ask the server to rename the name under the cursor; the edits are applied when the answer comes."""
        client = self.client_for(editor)
        if client is None:
            return False
        self.sync(editor)
        c = editor.textCursor()
        client.rename(editor.path, c.blockNumber(), c.positionInBlock(), new_name, lambda r: self.apply_edit(r))
        return True

    def quick_fixes(self, editor, callback):
        """callback([(title, workspace edit)]) with the fixes the server offers at the cursor."""
        client = self.client_for(editor)
        if client is None:
            return False
        self.sync(editor)
        c = editor.textCursor()
        line = c.blockNumber()
        near = [{"range": {"start": {"line": d["line"], "character": d["col"]}, "end": {"line": d["end_line"], "character": d["end_col"]}},
                 "severity": {"error": 1, "warning": 2, "info": 3, "hint": 4}.get(d["severity"], 1), "message": d["message"]}
                for d in getattr(editor, "diagnostics", []) if d["line"] <= line <= d["end_line"]]
        client.code_action(editor.path, line, c.positionInBlock(), near, callback)
        return True

    def apply_edit(self, edit):
        """Apply a WorkspaceEdit: open files change in the editor (one undo step each), other files on disk."""
        changes = edit_changes(edit)
        if not changes:
            self.message.emit("nothing changed")
            return 0
        done = 0
        for path, edits in changes.items():
            editor = next((e for p, e in self.editors.items() if str(Path(p)) == str(Path(path))), None)
            if editor is not None:
                text = editor.toPlainText()
                new = apply_text_edits(text, edits)
                if new != text:
                    cursor = editor.textCursor()
                    cursor.beginEditBlock()
                    cursor.select(QTextCursor.SelectionType.Document)
                    cursor.insertText(new)
                    cursor.endEditBlock()
                    done += 1
                continue
            try:
                p = Path(path)
                text = p.read_text(encoding="utf-8")
                new = apply_text_edits(text.replace("\r\n", "\n"), edits)
                if new != text.replace("\r\n", "\n"):
                    p.write_text(new, encoding="utf-8", newline="\n")
                    done += 1
            except OSError:
                continue
        self.message.emit(f"{done} file(s) changed")
        return done

    def status(self, editor):
        client = self.client_for(editor)
        return client.name if client is not None and client.is_ready else ""

    def stop_all(self):
        for client in self.clients.values():
            client.stop()
        self.clients.clear()

