"""A tiny debug adapter for the tests: stops once at line 2 of the launched program, then ends when told to continue."""
import json
import sys

stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
seq = 0
program = ""
breakpoints = []


def send(message):
    global seq
    seq += 1
    message["seq"] = seq
    body = json.dumps(message).encode()
    stdout.write(b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
    stdout.flush()


def read():
    length = None
    while True:
        line = stdin.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":")[1])
    return json.loads(stdin.read(length))


def respond(request, body=None):
    send({"type": "response", "request_seq": request["seq"], "success": True, "command": request["command"], "body": body or {}})


while True:
    request = read()
    if request is None:
        break
    command = request["command"]
    if command == "initialize":
        respond(request, {"supportsConfigurationDoneRequest": True})
    elif command == "launch":
        program = request["arguments"]["program"]
        respond(request)
        send({"type": "event", "event": "initialized"})
    elif command == "setBreakpoints":
        breakpoints = [b["line"] for b in request["arguments"]["breakpoints"]]
        respond(request, {"breakpoints": [{"verified": True, "line": n} for n in breakpoints]})
    elif command == "configurationDone":
        respond(request)
        send({"type": "event", "event": "output", "body": {"category": "stdout", "output": "hello from adapter\n"}})
        send({"type": "event", "event": "stopped", "body": {"reason": "breakpoint", "threadId": 1}})
    elif command == "stackTrace":
        line = breakpoints[0] if breakpoints else 2
        respond(request, {"stackFrames": [{"id": 7, "name": "main", "line": line, "column": 1, "source": {"path": program}}]})
    elif command == "scopes":
        respond(request, {"scopes": [{"name": "Locals", "variablesReference": 5}]})
    elif command == "variables":
        respond(request, {"variables": [{"name": "special variables", "value": "", "variablesReference": 9},
                                         {"name": "x", "value": "41", "variablesReference": 0}]})
    elif command in ("continue", "next"):
        respond(request, {})
        if command == "continue":
            send({"type": "event", "event": "terminated"})
        else:
            send({"type": "event", "event": "stopped", "body": {"reason": "step", "threadId": 1}})
    elif command == "disconnect":
        respond(request)
        break
    else:
        respond(request)
