"""Small encode/decode helpers for security work and CTFs: no network, everything runs on this computer."""
import base64
import binascii
import codecs
import hashlib
import urllib.parse


class ToolError(ValueError):
    """The input does not fit the tool (shown to the user as is)."""


def hexdump(data, width=16, offset=0):
    """Classic hex view: offset, hex bytes, printable characters."""
    lines = []
    for i in range(0, len(data), width):
        chunk = data[i:i + width]
        hexes = " ".join(f"{b:02x}" for b in chunk)
        text = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"{offset + i:08x}  {hexes:<{width * 3 - 1}}  |{text}|")
    return "\n".join(lines)


def _bytes(text):
    return text.encode("utf-8")


def b64_encode(text, key=""):
    return base64.b64encode(_bytes(text)).decode("ascii")


def b64_decode(text, key=""):
    cleaned = "".join(text.split())
    cleaned += "=" * (-len(cleaned) % 4)
    try:
        raw = base64.b64decode(cleaned, validate=False)
    except (binascii.Error, ValueError) as e:
        raise ToolError("not valid base64") from e
    return raw.decode("utf-8", errors="replace")


def hex_encode(text, key=""):
    return _bytes(text).hex()


def hex_decode(text, key=""):
    cleaned = "".join(text.replace("0x", " ").split())
    try:
        return bytes.fromhex(cleaned).decode("utf-8", errors="replace")
    except ValueError as e:
        raise ToolError("not valid hex") from e


def rot13(text, key=""):
    return codecs.encode(text, "rot13")


def caesar(text, key="3"):
    try:
        shift = int(key or "3") % 26
    except ValueError as e:
        raise ToolError("the key must be a number") from e
    out = []
    for ch in text:
        if "a" <= ch <= "z":
            out.append(chr((ord(ch) - 97 + shift) % 26 + 97))
        elif "A" <= ch <= "Z":
            out.append(chr((ord(ch) - 65 + shift) % 26 + 65))
        else:
            out.append(ch)
    return "".join(out)


def xor_text(text, key=""):
    """XOR the text with a repeating key; the result is shown as hex (xor again with the key, on hex input, to undo)."""
    if not key:
        raise ToolError("fill in a key")
    data = _bytes(text)
    k = _bytes(key)
    return bytes(b ^ k[i % len(k)] for i, b in enumerate(data)).hex()


def xor_hex(text, key=""):
    """The reverse of xor_text: hex in, plain text out."""
    if not key:
        raise ToolError("fill in a key")
    try:
        data = bytes.fromhex("".join(text.split()))
    except ValueError as e:
        raise ToolError("not valid hex") from e
    k = _bytes(key)
    return bytes(b ^ k[i % len(k)] for i, b in enumerate(data)).decode("utf-8", errors="replace")


def url_encode(text, key=""):
    return urllib.parse.quote(text, safe="")


def url_decode(text, key=""):
    return urllib.parse.unquote(text)


def binary_encode(text, key=""):
    return " ".join(f"{b:08b}" for b in _bytes(text))


def binary_decode(text, key=""):
    bits = "".join(text.split())
    if not bits or set(bits) - {"0", "1"} or len(bits) % 8:
        raise ToolError("binary input must be groups of 8 bits (0 and 1)")
    return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)).decode("utf-8", errors="replace")


def _hash(name):
    def run(text, key=""):
        return hashlib.new(name, _bytes(text)).hexdigest()
    return run


# (id, label, function, needs a key?)
TOOLS = [
    ("b64e", "Base64 encode", b64_encode, False), ("b64d", "Base64 decode", b64_decode, False),
    ("hexe", "Text to hex", hex_encode, False), ("hexd", "Hex to text", hex_decode, False),
    ("rot13", "ROT13", rot13, False), ("caesar", "Caesar shift (key = number)", caesar, True),
    ("xore", "XOR with key (text to hex)", xor_text, True), ("xord", "XOR with key (hex to text)", xor_hex, True),
    ("urle", "URL encode", url_encode, False), ("urld", "URL decode", url_decode, False),
    ("bine", "Text to binary", binary_encode, False), ("bind", "Binary to text", binary_decode, False),
    ("md5", "MD5", _hash("md5"), False), ("sha1", "SHA-1", _hash("sha1"), False), ("sha256", "SHA-256", _hash("sha256"), False),
]
BY_ID = {t[0]: t for t in TOOLS}


def apply(tool_id, text, key=""):
    """Run a tool; returns the result text. Raises ToolError with a readable message."""
    return BY_ID[tool_id][2](text, key)
