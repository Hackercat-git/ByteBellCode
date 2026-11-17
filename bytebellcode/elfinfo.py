"""Security properties of an ELF binary (like checksec): bits, endianness, PIE, NX, RELRO, stack canary, symbols.
Reads the file itself, runs nothing. Meant for CTF binaries and a first look at a program."""
import struct

PT_LOAD, PT_DYNAMIC, PT_GNU_STACK, PT_GNU_RELRO = 1, 2, 0x6474E551, 0x6474E552
DT_NEEDED, DT_FLAGS, DT_FLAGS_1, DT_BIND_NOW = 1, 30, 0x6FFFFFFB, 24
MACHINES = {3: "x86", 62: "x86-64", 40: "ARM", 183: "AArch64", 8: "MIPS", 243: "RISC-V", 20: "PowerPC", 21: "PowerPC64"}


class NotElf(ValueError):
    pass


def analyse(data):
    """dict with the properties of the ELF image in data (bytes). Raises NotElf for anything else."""
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise NotElf("not an ELF file")
    bits = 64 if data[4] == 2 else 32
    little = data[5] == 1
    e = "<" if little else ">"
    if bits == 64:
        e_type, machine = struct.unpack_from(e + "HH", data, 16)
        phoff, shoff = struct.unpack_from(e + "QQ", data, 32)
        phentsize, phnum, shentsize, shnum, shstrndx = struct.unpack_from(e + "HHHHH", data, 54)
    else:
        e_type, machine = struct.unpack_from(e + "HH", data, 16)
        phoff, shoff = struct.unpack_from(e + "II", data, 28)
        phentsize, phnum, shentsize, shnum, shstrndx = struct.unpack_from(e + "HHHHH", data, 42)

    nx = True                       # no PT_GNU_STACK header: unknown, Linux then defaults to executable on old kernels
    has_stack_header = False
    relro_segment = False
    dynamic = None
    loads = []
    for i in range(phnum):
        off = phoff + i * phentsize
        if off + phentsize > len(data):
            break
        if bits == 64:
            p_type, p_flags, p_offset, p_vaddr, _pa, p_filesz, _ms, _al = struct.unpack_from(e + "IIQQQQQQ", data, off)
        else:
            p_type, p_offset, p_vaddr, _pa, p_filesz, _ms, p_flags, _al = struct.unpack_from(e + "IIIIIIII", data, off)
        if p_type == PT_GNU_STACK:
            has_stack_header = True
            nx = not (p_flags & 1)
        elif p_type == PT_GNU_RELRO:
            relro_segment = True
        elif p_type == PT_DYNAMIC:
            dynamic = (p_offset, p_filesz)
        elif p_type == PT_LOAD:
            loads.append((p_vaddr, p_offset, p_filesz))
    if not has_stack_header:
        nx = False

    bind_now = False
    needed_offsets = []
    if dynamic:
        size = 16 if bits == 64 else 8
        off, length = dynamic
        for pos in range(off, min(off + length, len(data) - size + 1), size):
            tag, value = struct.unpack_from(e + ("qQ" if bits == 64 else "iI"), data, pos)
            if tag == 0:
                break
            if tag == DT_BIND_NOW or (tag == DT_FLAGS and value & 8) or (tag == DT_FLAGS_1 and value & 1):
                bind_now = True
            if tag == DT_NEEDED:
                needed_offsets.append(value)
    relro = "full" if relro_segment and bind_now else "partial" if relro_segment else "none"

    # symbol names (section headers) for the stack canary and a few interesting functions
    names = _symbol_names(data, bits, e, shoff, shentsize, shnum)
    canary = "__stack_chk_fail" in names or "__stack_chk_guard" in names
    risky = sorted(n for n in names if n in {"gets", "strcpy", "strcat", "sprintf", "system", "execve", "popen", "scanf"})
    return {
        "bits": bits, "endian": "little" if little else "big", "machine": MACHINES.get(machine, f"machine {machine}"),
        "type": {1: "relocatable", 2: "executable", 3: "shared object / PIE", 4: "core"}.get(e_type, str(e_type)),
        "pie": e_type == 3, "nx": nx, "relro": relro, "canary": canary,
        "stripped": not any(n for n in names if n in {"main", "_start"}) and len(names) < 5 and shnum > 0,
        "dangerous": risky, "symbols": len(names),
    }


def _symbol_names(data, bits, e, shoff, shentsize, shnum):
    names = set()
    if not shoff or not shnum:
        return names
    sections = []
    for i in range(shnum):
        off = shoff + i * shentsize
        if off + shentsize > len(data):
            break
        if bits == 64:
            _n, s_type, _f, _a, s_off, s_size, s_link, _i, _al, s_ent = struct.unpack_from(e + "IIQQQQIIQQ", data, off)
        else:
            _n, s_type, _f, _a, s_off, s_size, s_link, _i, _al, s_ent = struct.unpack_from(e + "IIIIIIIIII", data, off)
        sections.append((s_type, s_off, s_size, s_link, s_ent))
    for s_type, s_off, s_size, s_link, s_ent in sections:
        if s_type not in (2, 11) or not s_ent or s_link >= len(sections):        # SHT_SYMTAB, SHT_DYNSYM
            continue
        str_off, str_size = sections[s_link][1], sections[s_link][2]
        strings = data[str_off:str_off + str_size]
        for pos in range(s_off, min(s_off + s_size, len(data)) - s_ent + 1, s_ent):
            name_index = struct.unpack_from(e + "I", data, pos)[0]
            end = strings.find(b"\0", name_index)
            if name_index and end > name_index:
                names.add(strings[name_index:end].decode("ascii", "replace"))
    return names


def report(info):
    """Short text, one property per line."""
    def mark(ok, good="yes", bad="no"):
        return good if ok else bad
    lines = [
        f"Architecture : {info['machine']}, {info['bits']}-bit, {info['endian']}-endian",
        f"Type         : {info['type']}",
        f"PIE          : {mark(info['pie'])}",
        f"NX (no exec) : {mark(info['nx'])}",
        f"RELRO        : {info['relro']}",
        f"Stack canary : {mark(info['canary'])}",
        f"Symbols      : {info['symbols']}" + ("  (stripped?)" if info["stripped"] else ""),
    ]
    if info["dangerous"]:
        lines.append("Risky calls  : " + ", ".join(info["dangerous"]))
    return "\n".join(lines)


def analyse_file(path):
    with open(path, "rb") as f:
        return analyse(f.read(64 * 1024 * 1024))


def sections(data):
    """[(name, file offset, size)] of the sections that have bytes in the file, in order. [] for a stripped or odd file.
    Used to jump to .text, .rodata, .data ... in the hex editor."""
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise NotElf("not an ELF file")
    bits = 64 if data[4] == 2 else 32
    e = "<" if data[5] == 1 else ">"
    try:
        if bits == 64:
            shoff = struct.unpack_from(e + "Q", data, 40)[0]
            shentsize, shnum, shstrndx = struct.unpack_from(e + "HHH", data, 58)
        else:
            shoff = struct.unpack_from(e + "I", data, 32)[0]
            shentsize, shnum, shstrndx = struct.unpack_from(e + "HHH", data, 46)
        if not shoff or not shnum:
            return []
        raw = []
        for i in range(shnum):
            base = shoff + i * shentsize
            if bits == 64:
                name, kind, _flags, _addr, offset, size = struct.unpack_from(e + "IIQQQQ", data, base)
            else:
                name, kind, _flags, _addr, offset, size = struct.unpack_from(e + "IIIIII", data, base)
            raw.append((name, kind, offset, size))
        _n, _k, str_off, str_size = raw[shstrndx]
        names = data[str_off:str_off + str_size]
    except (struct.error, IndexError):
        return []
    out = []
    for name, kind, offset, size in raw:
        if kind == 0 or kind == 8 or not size or offset + size > len(data):      # null, NOBITS (.bss), empty
            continue
        end = names.find(b"\0", name)
        out.append((names[name:end if end >= 0 else None].decode("ascii", "replace"), offset, size))
    return out
