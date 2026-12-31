"""Check cartridge dimensions and report contiguous space for more game code."""
from pathlib import Path
import re

BUILD = Path(__file__).resolve().parents[1] / "build"


def free_bytes(path, cart):
    # ld65 prints inclusive end addresses. Switchable banks have identical
    # CPU addresses, so select each boundary by segment name.
    table = path.read_text().split("Segment list:", 1)[1].split("Exports list", 1)[0]
    spans = {name: (int(start,16),int(end,16)+1)
             for name,start,end in re.findall(
                 r"^(\w+)\s+([\dA-Fa-f]{6})\s+([\dA-Fa-f]{6})\s", table, re.M)}
    # Stock and pastel reserve the top of bank zero for audio. Silent
    # uses the whole bank. The six interrupt vector bytes are always fixed.
    limits = [spans.get("MUSIC_LO",(0xC000,))[0], 0xC000, 0xC000, spans["VECTORS"][0]]
    ends = [spans[f"BANK{i}_RO"][1] for i in range(3)] + [spans["RODATA"][1]]
    gaps = [limit-end for limit,end in zip(limits,ends)]
    if min(gaps) < 0 or spans["VECTORS"] != (0xFFFA,0x10000):
        raise ValueError(f"{path.name} has an invalid PRG layout")
    for bank, (end, limit) in enumerate(zip(ends, limits)):
        offset = 16 + bank*0x4000 - (0xC000 if bank == 3 else 0x8000)
        if any(cart[offset+end:offset+limit]):
            raise ValueError(f"{path.name} reports occupied bytes as free in bank {bank}")
    return gaps


def check():
    print("Free PRG bytes          bank 0  bank 1  bank 2   fixed")
    for variant in ("", "_pastel", "_silent", "_copro"):
        name = "medschool" + variant
        cart = (BUILD / (name+".nes")).read_bytes()
        # NES 2.0, four 16 KiB PRG banks, one CHR bank, battery and 8 KiB
        # nonvolatile PRG RAM. Only the copro mapper identifier differs.
        mapper = b"\x43\x68" if variant == "_copro" else b"\x13\x08"
        header = b"NES\x1a\x04\x01" + mapper + b"\x00\x00\x70" + bytes(5)
        if cart[:16] != header or len(cart) != 16 + 65536 + 8192:
            raise ValueError(f"{name} has an unexpected cartridge header or size")
        if not variant:
            stock = cart
        if variant == "_copro":
            if cart[16:] != stock[16:]:
                raise ValueError("copro payload does not match stock")
            name_map = "medschool"
        else:
            name_map = name
        gaps = free_bytes(BUILD / (name_map+".map"), cart)
        print(f"{name:<22}" + "".join(f"{gap:8d}" for gap in gaps))


if __name__ == "__main__":
    check()
