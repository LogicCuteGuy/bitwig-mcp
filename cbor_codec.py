import struct
class F16(float): pass
class F32(float): pass
def loads(b):
    v, i = _d(b, 0); return v
def _n(b, i, ai):
    if ai < 24: return ai, i
    if ai == 24: return b[i], i + 1
    if ai == 25: return struct.unpack(">H", b[i:i+2])[0], i + 2
    if ai == 26: return struct.unpack(">I", b[i:i+4])[0], i + 4
    if ai == 27: return struct.unpack(">Q", b[i:i+8])[0], i + 8
    raise ValueError(ai)
def _d(b, i):
    ib = b[i]; i += 1; mt, ai = ib >> 5, ib & 31
    if mt == 7:
        if ai == 20: return False, i
        if ai == 21: return True, i
        if ai == 22: return None, i
        if ai == 25:
            return F16(struct.unpack(">e", b[i:i+2])[0]), i + 2
        if ai == 26: return F32(struct.unpack(">f", b[i:i+4])[0]), i + 4
        if ai == 27: return struct.unpack(">d", b[i:i+8])[0], i + 8
        raise ValueError(("simple", ai))
    n, i = _n(b, i, ai)
    if mt == 0: return n, i
    if mt == 1: return -1 - n, i
    if mt == 2: return b[i:i+n], i + n
    if mt == 3: return b[i:i+n].decode(), i + n
    if mt == 4:
        out = []
        for _ in range(n): v, i = _d(b, i); out.append(v)
        return out, i
    if mt == 5:
        out = {}
        for _ in range(n): k, i = _d(b, i); v, i = _d(b, i); out[k] = v
        return out, i
    if mt == 6: return _d(b, i)


def dumps(v):
    out = bytearray(); _e(v, out); return bytes(out)
def _h(mt, n, out):
    if n < 24: out.append(mt << 5 | n)
    elif n < 256: out += bytes([mt << 5 | 24, n])
    elif n < 65536: out += bytes([mt << 5 | 25]) + struct.pack(">H", n)
    elif n < 1 << 32: out += bytes([mt << 5 | 26]) + struct.pack(">I", n)
    else: out += bytes([mt << 5 | 27]) + struct.pack(">Q", n)
def _e(v, out):
    if v is False: out.append(0xF4)
    elif v is True: out.append(0xF5)
    elif v is None: out.append(0xF6)
    elif isinstance(v, int): _h(0, v, out) if v >= 0 else _h(1, -1 - v, out)
    elif isinstance(v, F16): out += b"\xf9" + struct.pack(">e", v)
    elif isinstance(v, F32): out += b"\xfa" + struct.pack(">f", v)
    elif isinstance(v, float): out += b"\xfb" + struct.pack(">d", v)
    elif isinstance(v, str): b = v.encode(); _h(3, len(b), out); out += b
    elif isinstance(v, (bytes, bytearray)): _h(2, len(v), out); out += v
    elif isinstance(v, list): _h(4, len(v), out); [_e(x, out) for x in v]
    elif isinstance(v, dict): _h(5, len(v), out); [(_e(k, out), _e(x, out)) for k, x in v.items()]
    else: raise TypeError(type(v))
