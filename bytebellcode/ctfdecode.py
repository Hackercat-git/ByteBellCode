"""CTF decoder: base64, hex, URL, ROT13, XOR, binary, morse and more. detect() tries them all on a text and
lists the results that look like readable text or a flag; a panel shows the result of each step."""
import base64
import binascii
import re
import string
import urllib.parse

from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from .i18n import tr

FLAG = re.compile(r"[A-Za-z0-9_]{2,12}\{[^}\n]{1,200}\}")
MORSE = {".-": "A", "-...": "B", "-.-.": "C", "-..": "D", ".": "E", "..-.": "F", "--.": "G", "....": "H", "..": "I", ".---": "J",
         "-.-": "K", ".-..": "L", "--": "M", "-.": "N", "---": "O", ".--.": "P", "--.-": "Q", ".-.": "R", "...": "S", "-": "T",
         "..-": "U", "...-": "V", ".--": "W", "-..-": "X", "-.--": "Y", "--..": "Z", "-----": "0", ".----": "1", "..---": "2",
         "...--": "3", "....-": "4", ".....": "5", "-....": "6", "--...": "7", "---..": "8", "----.": "9"}
BASE32_TEXT = re.compile(r"^[A-Z2-7=\s]+$")


def _text(data):
    """bytes to str when it is (mostly) printable, else None."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
        if sum(32 <= b < 127 or b in (9, 10, 13) for b in data) < 0.9 * len(data):
            return None
    if not text or sum(c.isprintable() or c in "\t\n\r" for c in text) < 0.9 * len(text):
        return None
    return text


def b64_decode(text):
    clean = re.sub(r"\s+", "", text)
    clean += "=" * (-len(clean) % 4)
    try:
        return base64.b64decode(clean, validate=True)
    except (binascii.Error, ValueError):
        return base64.urlsafe_b64decode(clean)


def hex_decode(text):
    clean = re.sub(r"(0x|\\x|[\s:,-])", "", text)
    if len(clean) % 2 or not re.fullmatch(r"[0-9a-fA-F]+", clean):
        raise ValueError("not hex")
    return bytes.fromhex(clean)


def binary_decode(text):
    bits = re.sub(r"\s+", "", text)
    if not bits or len(bits) % 8 or set(bits) - {"0", "1"}:
        raise ValueError("not binary")
    return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8))


def rot(text, n):
    out = []
    for c in text:
        if "a" <= c <= "z":
            out.append(chr((ord(c) - 97 + n) % 26 + 97))
        elif "A" <= c <= "Z":
            out.append(chr((ord(c) - 65 + n) % 26 + 65))
        else:
            out.append(c)
    return "".join(out)


def morse_decode(text):
    if not text.strip() or set(text) - set(".-/ ") - set(string.whitespace):
        raise ValueError("not morse")
    words = re.split(r"\s{2,}|/", text.strip())
    out = []
    for word in words:
        try:
            letters = [MORSE[c] for c in word.split()]
        except KeyError as e:
            raise ValueError("not morse") from e
        out.append("".join(letters))
    if not any(out):
        raise ValueError("not morse")
    return " ".join(out).encode()


def xor_single(data, key):
    return bytes(b ^ key for b in data)


def xor_key(data, key):
    return bytes(b ^ key[i % len(key)] for i, b in enumerate(data))


DECODERS = {
    "base64": lambda s: b64_decode(s),
    "base32": lambda s: base64.b32decode(re.sub(r"\s+", "", s).upper() + "=" * (-len(re.sub(r"\s+", "", s)) % 8)),
    "hex": lambda s: hex_decode(s),
    "binary": lambda s: binary_decode(s),
    "url": lambda s: urllib.parse.unquote(s).encode(),
    "rot13": lambda s: rot(s, 13).encode(),
    "reverse": lambda s: s[::-1].encode(),
    "morse": lambda s: morse_decode(s),
    "decimal bytes": lambda s: bytes(int(x) for x in re.split(r"[\s,]+", s.strip())),
}
ENCODERS = {
    "base64": lambda b: base64.b64encode(b),
    "base32": lambda b: base64.b32encode(b),
    "hex": lambda b: b.hex().encode(),
    "binary": lambda b: " ".join(f"{x:08b}" for x in b).encode(),
    "url": lambda b: urllib.parse.quote(b.decode("utf-8", "replace"), safe="").encode(),
    "rot13": lambda b: rot(b.decode("utf-8", "replace"), 13).encode(),
    "reverse": lambda b: b.decode("utf-8", "replace")[::-1].encode(),
}


def decode(kind, text):
    """Decoded text for one method, or raises ValueError."""
    try:
        data = DECODERS[kind](text)
    except (KeyError, ValueError, binascii.Error, UnicodeError) as e:
        raise ValueError(str(e)) from e
    shown = _text(data)
    if shown is None:
        return data.hex() + "  (binary)"
    return shown


def encode(kind, text):
    return ENCODERS[kind](text.encode("utf-8")).decode("utf-8", "replace")


def find_flags(text):
    return FLAG.findall(text)


def detect(text, depth=3):
    """Try every decoder, and the decoded results again (up to depth steps). Returns [(path like 'base64 > hex', result, has_flag)]
    for results that are readable text, flags first. Rot and XOR-with-one-byte are tried as brute force."""
    results, seen = [], {text}

    def walk(current, path, level):
        if level > depth:
            return
        for name in DECODERS:
            try:
                data = DECODERS[name](current)
            except (ValueError, binascii.Error, UnicodeError):
                continue
            shown = _text(data)
            if not shown or shown in seen or shown == current:
                continue
            seen.add(shown)
            results.append((" > ".join(path + [name]), shown, bool(find_flags(shown))))
            walk(shown, path + [name], level + 1)
        for n in range(1, 26):
            if n == 13:
                continue
            rotated = rot(current, n)
            if find_flags(rotated) and rotated not in seen:
                seen.add(rotated)
                results.append((" > ".join(path + [f"rot{n}"]), rotated, True))
    walk(text, [], 1)
    candidates = [("", text.encode("utf-8", "replace"))]
    for name in ("hex", "base64", "binary"):                # xor is mostly used on bytes that were hex or base64 encoded
        try:
            candidates.append((name + " > ", DECODERS[name](text)))
        except (ValueError, binascii.Error, UnicodeError):
            pass
    for prefix, data in candidates:
        for key in range(1, 256):
            shown = _text(xor_single(data, key))
            if shown and find_flags(shown) and shown not in seen:
                seen.add(shown)
                results.append((f"{prefix}xor 0x{key:02x}", shown, True))
    results.sort(key=lambda r: (not r[2], len(r[0])))
    return results


class DecoderPanel(QWidget):
    def __init__(self, window=None):
        super().__init__()
        self.window = window
        self.input = QPlainTextEdit()
        self.input.setPlaceholderText(tr("Paste text to decode"))
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.method = QComboBox()
        self.method.addItems(list(DECODERS))
        self.key = QLineEdit()
        self.key.setPlaceholderText(tr("XOR key (text or 0x..)"))
        self.decode_button = QPushButton(tr("Decode"))
        self.encode_button = QPushButton(tr("Encode"))
        self.auto_button = QPushButton(tr("Try everything"))
        self.xor_button = QPushButton(tr("XOR"))
        self.status = QLabel("")
        self.status.setObjectName("sub")
        row = QHBoxLayout()
        for w in (self.method, self.decode_button, self.encode_button, self.auto_button, self.key, self.xor_button):
            row.addWidget(w)
        box = QVBoxLayout(self)
        box.addWidget(self.input, 1)
        box.addLayout(row)
        box.addWidget(self.output, 2)
        box.addWidget(self.status)
        self.decode_button.clicked.connect(self.do_decode)
        self.encode_button.clicked.connect(self.do_encode)
        self.auto_button.clicked.connect(self.do_auto)
        self.xor_button.clicked.connect(self.do_xor)

    def do_decode(self):
        try:
            self.output.setPlainText(decode(self.method.currentText(), self.input.toPlainText()))
            self.status.setText("")
        except ValueError:
            self.output.setPlainText("")
            self.status.setText(tr("That is not valid {kind}.").format(kind=self.method.currentText()))

    def do_encode(self):
        self.output.setPlainText(encode(self.method.currentText(), self.input.toPlainText()))
        self.status.setText("")

    def do_auto(self):
        found = detect(self.input.toPlainText())
        if not found:
            self.output.setPlainText("")
            self.status.setText(tr("Nothing readable found."))
            return
        self.output.setPlainText("\n\n".join(f"[{'FLAG ' if flag else ''}{path}]\n{result}" for path, result, flag in found[:20]))
        self.status.setText(tr("{n} results").format(n=len(found)))

    def do_xor(self):
        key = self.key.text()
        if not key:
            return
        try:
            kb = bytes.fromhex(key[2:]) if key.lower().startswith("0x") else key.encode()
            if not kb:
                raise ValueError
        except ValueError:
            self.status.setText(tr("That is not a valid key."))
            return
        data = self.input.toPlainText().encode("utf-8", "replace")
        try:
            data = hex_decode(self.input.toPlainText())
        except ValueError:
            pass
        out = xor_key(data, kb)
        self.output.setPlainText(_text(out) or out.hex())
        self.status.setText("")
