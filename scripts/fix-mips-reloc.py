#!/usr/bin/env python3
"""Work around an lld -r MIPS REL HI16/LO16 carry bug for section symbols.

When ld.lld -r merges input sections, R_MIPS_HI16/R_MIPS_LO16 pairs that
reference a section symbol can end up with an addend whose low 16 bits have
the sign bit set while the HI16 immediate has not been incremented.  The
MIPS module loader then computes a target one 64K block before the intended
one.  Detect such pairs (the computed offset falls outside the target
section, while +/- 64K lands inside it) and adjust the HI16 immediate.
"""
import struct
import sys

EM_MIPS = 8
SHT_SYMTAB = 2
SHT_REL = 9
STT_SECTION = 3
R_MIPS_HI16 = 5
R_MIPS_LO16 = 6


def fix(path, dry_run=False):
    data = bytearray(open(path, 'rb').read())
    if data[:4] != b'\x7fELF' or data[4] != 1 or data[5] != 1:
        raise SystemExit(f'{path}: not a little-endian ELF32 file')
    e_shoff, = struct.unpack_from('<I', data, 32)
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from('<HHH', data, 46)
    sections = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        (sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size,
         sh_link, sh_info, sh_addralign, sh_entsize) = struct.unpack_from(
            '<IIIIIIIIII', data, off)
        sections.append({
            'name_off': sh_name, 'type': sh_type, 'offset': sh_offset,
            'size': sh_size, 'link': sh_link, 'info': sh_info,
            'entsize': sh_entsize,
        })
    shstr = sections[e_shstrndx]
    def sname(i):
        start = shstr['offset'] + sections[i]['name_off']
        end = data.index(b'\0', start)
        return data[start:end].decode('latin1')

    symtab = next((s for s in sections if s['type'] == SHT_SYMTAB), None)
    if symtab is None:
        raise SystemExit(f'{path}: no symtab')
    nsyms = symtab['size'] // 16
    symbols = []
    for i in range(nsyms):
        off = symtab['offset'] + i * 16
        st_name, st_value, st_size, st_info, st_other, st_shndx = \
            struct.unpack_from('<IIIBBH', data, off)
        symbols.append({
            'value': st_value, 'size': st_size,
            'type': st_info & 0xf, 'shndx': st_shndx,
        })

    fixed = 0
    for si, sec in enumerate(sections):
        if sec['type'] != SHT_REL:
            continue
        target_idx = sec['info']
        target_sec = sections[target_idx]
        tname = sname(target_idx)
        rel_off = sec['offset']
        rel_size = sec['size']
        pending = []  # list of (rel_offset, sym_idx, hi_insn_offset)
        for ro in range(0, rel_size, 8):
            r_offset, r_info = struct.unpack_from('<II', data, rel_off + ro)
            sym_idx = r_info >> 8
            r_type = r_info & 0xff
            insn_off = target_sec['offset'] + r_offset
            if r_type == R_MIPS_HI16:
                pending.append((r_offset, sym_idx, insn_off))
                continue
            if r_type != R_MIPS_LO16:
                continue
            # All queued HI16 relocations with the same symbol are resolved
            # when this LO16 is seen (same model as arch/mips module.c).
            remaining = []
            for p_off, p_sym, p_insn in pending:
                if p_sym != sym_idx:
                    remaining.append((p_off, p_sym, p_insn))
                    continue
                sym = symbols[p_sym]
                if (sym['type'] != STT_SECTION or sym['shndx'] >= len(sections)):
                    continue
                sec_idx = sym['shndx']
                sec_size = sections[sec_idx]['size']
                sname_sec = sname(sec_idx)
                # Only code/data section-relative relocations are expected.
                if sname_sec not in ('.text', '.rodata', '.init.text', '.exit.text'):
                    continue
                hi_word, = struct.unpack_from('<I', data, p_insn)
                lo_word, = struct.unpack_from('<I', data, insn_off)
                hi_imm = hi_word & 0xffff
                lo_imm = lo_word & 0xffff
                vallo = (lo_imm ^ 0x8000) - 0x8000
                target = (hi_imm << 16) + vallo
                if 0 <= target < sec_size:
                    continue
                # Try adjusting the HI16 addend by a multiple of 64K.
                for delta in (1, -1, 2, -2):
                    cand = target + delta * 0x10000
                    if 0 <= cand < sec_size:
                        new_hi = (hi_imm + delta) & 0xffff
                        new_word = (hi_word & ~0xffff) | new_hi
                        print(f'{path}: fix {sname_sec} reloc@{p_off:#x}: '
                              f'hi {hi_imm:#x}->{new_hi:#x} lo {lo_imm:#x} '
                              f'target {target:#x}->{cand:#x}')
                        if not dry_run:
                            struct.pack_into('<I', data, p_insn, new_word)
                        fixed += 1
                        break
                else:
                    print(f'{path}: WARNING: unfixable section reloc '
                          f'{sname_sec}@{p_off:#x} target {target:#x}')
            pending = remaining
    if fixed and not dry_run:
        open(path, 'wb').write(data)
    return fixed


if __name__ == '__main__':
    dry = '--dry-run' in sys.argv
    files = [a for a in sys.argv[1:] if a != '--dry-run']
    if not files:
        raise SystemExit('usage: fix-mips-reloc.py [--dry-run] FILE.ko [...]')
    total = 0
    for f in files:
        total += fix(f, dry)
    print(f'fixed {total} relocation(s)')
