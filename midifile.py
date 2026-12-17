"""Minimal Standard MIDI File reader: returns ticks-per-beat and notes (track, ch, key, start_beat, dur_beats, vel)."""
import struct


def read(path):
    b = open(path, "rb").read()
    assert b[:4] == b"MThd"
    fmt, ntr, tpb = struct.unpack(">HHH", b[8:14])
    pos, notes, meta = 14, [], []
    for t in range(ntr):
        assert b[pos:pos + 4] == b"MTrk", b[pos:pos + 4]
        ln = struct.unpack(">I", b[pos + 4:pos + 8])[0]
        d, p, end = b, pos + 8, pos + 8 + ln
        tick, status, on = 0, 0, {}
        while p < end:
            v = 0
            while True:
                c = d[p]; p += 1; v = (v << 7) | (c & 0x7F)
                if c < 0x80: break
            tick += v
            if d[p] >= 0x80: status = d[p]; p += 1
            if status == 0xFF:
                typ = d[p]; p += 1
                l = 0
                while True:
                    c = d[p]; p += 1; l = (l << 7) | (c & 0x7F)
                    if c < 0x80: break
                meta.append((t, tick, typ, d[p:p + l])); p += l
            elif status in (0xF0, 0xF7):
                l = 0
                while True:
                    c = d[p]; p += 1; l = (l << 7) | (c & 0x7F)
                    if c < 0x80: break
                p += l
            else:
                hi, ch = status & 0xF0, status & 0x0F
                n = 1 if hi in (0xC0, 0xD0) else 2
                a = d[p:p + n]; p += n
                if hi == 0x90 and a[1] > 0:
                    on.setdefault((ch, a[0]), []).append((tick, a[1]))
                elif hi in (0x80, 0x90):
                    if on.get((ch, a[0])):
                        st, vel = on[(ch, a[0])].pop(0)
                        notes.append((t, ch, a[0], st / tpb, (tick - st) / tpb, vel))
        pos = end
    return tpb, sorted(notes, key=lambda n: (n[3], n[2])), meta
