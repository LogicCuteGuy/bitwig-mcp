import json
"""Plugin presets for Bitwig: convert Serum 2 .SerumPreset files to VST3 .vstpreset state Bitwig can load.

A .SerumPreset is an XferJson container (JSON header + [u32 size, u32 2, zstd(CBOR)]). Serum 2's VST3
processor state uses the same container and CBOR schema, plus "component": "processor" in the CBOR map.
Needs the `zstandard` package (pip install zstandard).
"""
import hashlib, json, os, struct

import cbor_codec as cbor
import platformx as px

SERUM2_CID = b"56534558667350736572756D20320000"
CACHE = os.path.join(px.MCP_DATA, "presets")
SERUM2_DIR = px.SERUM2_PRESETS


def _xfer_read(b):
    n = struct.unpack("<Q", b[9:17])[0]
    return json.loads(b[17:17 + n]), b[17 + n:]


def _xfer(header, payload):
    js = json.dumps(header, separators=(",", ":")).encode()
    return b"XferJson\x00" + struct.pack("<Q", len(js)) + js + payload


def serum2_vstpreset(src):
    """Convert a .SerumPreset to a cached .vstpreset; returns its path."""
    import zstandard
    os.makedirs(CACHE, exist_ok=True)
    dst = os.path.join(CACHE, os.path.splitext(os.path.basename(src))[0] + ".vstpreset")
    if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
        return dst
    b = open(src, "rb").read()
    if b[:8] != b"XferJson":
        raise ValueError(f"not a Serum 2 preset: {src}")
    _, pl = _xfer_read(b)
    size = struct.unpack("<I", pl[:4])[0]
    data = cbor.loads(zstandard.ZstdDecompressor().decompress(pl[8:], max_output_size=size))
    data["component"] = "processor"
    raw = cbor.dumps(dict(sorted(data.items())))
    c = zstandard.ZstdCompressor(level=3).compress(raw)
    comp = _xfer({"component": "processor", "hash": hashlib.md5(c).hexdigest(), "product": "Serum2",
                  "productVersion": "2.1.2", "url": "https://xferrecords.com/", "vendor": "Xfer Records",
                  "version": 10.0}, struct.pack("<II", len(raw), 2) + c)
    with open(dst, "wb") as f:
        f.write(b"VST3" + struct.pack("<I", 1) + SERUM2_CID + struct.pack("<Q", 48 + len(comp)) + comp
                + b"List" + struct.pack("<I", 1) + b"Comp" + struct.pack("<QQ", 48, len(comp)))
    return dst


def find_serum2(query, limit=20):
    words = query.lower().split()
    out = []
    for root, _, files in os.walk(SERUM2_DIR):
        for f in files:
            if f.endswith(".SerumPreset") and all(w in os.path.join(root, f).lower() for w in words):
                out.append(os.path.join(root, f))
    return sorted(out, key=len)[:limit]


def vst3_plugins():
    """Installed VST3 plugins from Bitwig's scan cache: [{name, vendor, id, category}]."""
    import glob, re
    caches = glob.glob(os.path.join(px.BITWIG_DATA, "cache", "vst3-metadata-*"))
    if not caches:
        return []
    b = open(max(caches, key=os.path.getmtime), "rb").read()
    out, seen = [], set()
    def field(tag, blk):
        i = blk.rfind(tag + b"\x08\x00\x00\x00")
        if i < 0:
            return ""
        n = blk[i + 6]
        return blk[i + 7:i + 7 + n].decode("utf-8", "replace")
    for m in re.finditer(rb"\x03\xe2\x08\x00\x00\x00 ([0-9A-F]{32})", b):
        blk = b[max(0, m.start() - 600):m.start()]
        blk = blk[blk.rfind(b"meta"):] if b"meta" in blk else blk
        cid = m.group(1).decode()
        name = field(b"\x03\xe4", blk)
        if cid in seen or not name:
            continue
        seen.add(cid)
        out.append({"name": name, "vendor": field(b"\x03\xe6", blk), "category": field(b"\x03\xe3", blk), "id": cid})
    return out


def bitwig_devices():
    """Bitwig stock devices from Bitwig's device index: {name: uuid-string}."""
    import glob, re, uuid
    idx = glob.glob(os.path.join(px.BITWIG_DATA, "index", "*-bitwig-devices.index"))
    if not idx:
        return {}
    b = open(idx[0], "rb").read()
    out = {}
    marker = b"\xc0v\xa97\xa0\x01"
    for m in re.finditer(rb"([\x20-\x7e]{1,60})\.bwdevice", b):
        name = m.group(1).decode("utf-8", "replace")
        name = re.sub(r"^[^A-Za-z0-9]+", "", name[1:] if len(name) > 1 and not name[0].isalnum() else name)
        j = b.find(marker, m.end(), m.end() + 64)
        if j < 0:
            continue
        raw = b[j + len(marker) + 11:j + len(marker) + 27]
        if len(raw) != 16:
            continue
        lo, hi = struct.unpack("<QQ", raw)
        out[name] = str(uuid.UUID(bytes=struct.pack(">QQ", hi, lo)))
    return out



# ---------------------------------------------------------------- all plugin formats (Bitwig's scan caches)
FORMAT_ORDER = ("clap", "vst3", "au3", "vst2", "au2")   # preference after Bitwig stock devices (user rule: CLAP first)


def _records(path):
    """Split one of Bitwig's *-metadata-* caches into per-plugin records of tagged fields."""
    import re
    b = open(path, "rb").read()
    out = []
    for r in b.split(b"meta")[1:]:
        f = {}
        for m in re.finditer(rb"(..)\x08\x00\x00\x00(.)", r[:1200], re.S):
            tag, n = m.group(1).hex(), m.group(2)[0]
            val = r[m.end():m.end() + n].decode("utf-8", "replace")
            f.setdefault(tag, val)
        m = re.search(rb"\x03\xe2\x03(....)", r[:1200], re.S)         # VST2 unique id (4-char code, int)
        if m:
            f["vst2_id"] = int.from_bytes(m.group(1), "big")
        if f.get("03e4"):
            out.append(f)
    return out


def _pe_bits(path):
    """32 or 64 from a Windows DLL's PE header (None if unknown)."""
    try:
        with open(path, "rb") as fh:
            h = fh.read(4096)
        off = int.from_bytes(h[0x3c:0x40], "little")
        machine = int.from_bytes(h[off + 4:off + 6], "little")
        return {0x14c: 32, 0x8664: 64, 0xaa64: 64}.get(machine)
    except (OSError, ValueError):
        return None


def _latest(pattern):
    import glob
    caches = glob.glob(os.path.join(px.BITWIG_DATA, "cache", pattern))
    return max(caches, key=os.path.getmtime) if caches else None


def all_plugins():
    """Every scanned plugin: [{name, vendor, category, format, id, path, bits}] across CLAP, VST3, VST2, AU."""
    out, seen = [], set()
    def add(d):
        k = (d["format"], str(d["id"]))
        if d["id"] not in (None, "") and k not in seen:
            seen.add(k); out.append(d)
    f = _latest("clap-metadata-*")
    for r in (_records(f) if f else []):
        add({"name": r["03e4"], "vendor": r.get("03e6", ""), "category": r.get("03e3", ""), "format": "clap",
             "id": r.get("2ec4"), "path": r.get("03ec", ""), "bits": 64})
    for p in vst3_plugins():
        add({**p, "format": "vst3", "path": "", "bits": 64})
    f = _latest("vst-metadata-*")
    for r in (_records(f) if f else []):
        path = r.get("03ec", "")
        add({"name": r["03e4"], "vendor": r.get("03e6", ""), "category": r.get("03e3", ""), "format": "vst2",
             "id": r.get("vst2_id"), "path": path, "bits": _pe_bits(path) if px.WINDOWS else 64})
    f = _latest("au*-metadata-*")                                       # macOS Audio Units (listing only)
    for r in (_records(f) if f else []):
        add({"name": r["03e4"], "vendor": r.get("03e6", ""), "category": r.get("03e3", ""), "format": "au",
             "id": r.get("03ec", r["03e4"]), "path": r.get("03ec", ""), "bits": 64})
    return out


def pick_plugin(name, fmt=None):
    """Best match for a name: exact name first, then substring; then format order CLAP > VST3 > VST2 (64 before 32)."""
    q = name.lower()
    ps = [p for p in all_plugins() if not fmt or p["format"] == fmt]
    hits = [p for p in ps if p["name"].lower() == q] or [p for p in ps if q in p["name"].lower()]
    rank = {"clap": 0, "vst3": 1, "au": 2, "vst2": 3}
    hits.sort(key=lambda p: (rank.get(p["format"], 9), -(p.get("bits") or 64)))
    return hits


def ozone_state(template):
    """iZotope Ozone 12 VST3 state (Bitwig plugin-states/<id>.vstpreset) -> (dict, raw bytes). Component chunk =
    u32 magic 0x00688ADE, u32 4, u32 size of what follows (4 + zlib), u32 json size, zlib(JSON {"Type", "Value"} tree).
    A wrong size field makes Bitwig drop the preset silently (no device appears)."""
    import zlib
    b = open(template, "rb").read()
    if b[:4] != b"VST3" or struct.unpack("<I", b[48:52])[0] != 0x00688ADE:
        raise ValueError(f"not an Ozone state: {template}")
    return json.loads(zlib.decompress(b[64:60 + struct.unpack("<I", b[56:60])[0]])), b


def ozone_vstpreset(template, preset_xml, dst, params=None, chain=None):
    """Ozone 12 preset (.xml from Ozone's Presets folder: modules with Enabled="1", <Param ElementID ParamID Value>,
    ElementChain ExtraBytes = module order) -> a .vstpreset made from a real saved state (`template`), loadable with
    bitwig_load_preset - no GUI. params = {("Maximizer", "Threshold"): -6.0, ...} overrides after the preset.
    Values are in display units (dB, Hz, %), like the preset's. chain = module names in order (overrides the preset's:
    'Equalizer', 'Dynamics', 'Stereo Imager', 'Exciter', 'Low End Focus', 'Stabilizer', 'Maximizer', ...)."""
    import xml.etree.ElementTree as ET
    st, _ = ozone_state(template)
    els = st["DSP State"]["Value"]["DSP Elements"]["Value"]
    root = ET.parse(preset_xml).getroot()
    num = lambda v: float(v.replace(",", "."))
    vals = {}
    for prm in root.iter("Param"):
        vals[(prm.get("ElementID"), prm.get("ParamID"))] = prm.get("Value")
    for prm in root.iter("ExtraBytes"):
        if prm.get("ElementID") == "ElementChain":
            els["ElementChain"]["Value"]["Extra Bytes"] = {"Type": "Base64", "Value": prm.get("Data")}
    if ("Maximizer", "Threshold") in vals:              # older presets: Threshold; Ozone 12 state: Gain = -Threshold
        vals[("Maximizer", "Gain")] = str(-num(vals.pop(("Maximizer", "Threshold"))))
    for k, v in (params or {}).items():
        vals[k] = str(v)
    if chain:                                   # ElementChain bytes: per module b"\0" + u32 len + name
        import base64
        raw = b"".join(b"\0" + struct.pack("<I", len(m)) + m.encode() for m in chain)
        els["ElementChain"]["Value"]["Extra Bytes"] = {"Type": "Base64", "Value": base64.b64encode(raw).decode()}
    skipped = []
    for (el, pid), v in vals.items():
        node = els.get(el, {}).get("Value", {}).get(pid)
        if not node:
            skipped.append(f"{el}/{pid}"); continue
        node["Value"] = {"Float": num, "UInt": lambda x: int(num(x)), "Bool": lambda x: num(x) != 0}.get(node["Type"], str)(v)
    encode_state(template, json.dumps(st, indent=4), dst)
    return {"file": dst, "set": len(vals) - len(skipped), "skipped": skipped}


def decode_state(path):
    """A VST3 state file -> (format, text): 'xml' (JUCE VC2!), 'json' (iZotope zlib JSON) or 'bin' (opaque bytes)."""
    b = open(path, "rb").read()
    comp = b[48:struct.unpack("<Q", b[40:48])[0]]
    if comp[:4] == b"VC2!":
        return "xml", comp[8:8 + struct.unpack("<I", comp[4:8])[0]].decode("utf-8")
    if comp[:4] == struct.pack("<I", 0x00688ADE):
        return "json", json.dumps(ozone_state(path)[0], indent=4)
    return "bin", comp


def encode_state(template, text, dst):
    """Inverse of decode_state: put edited XML/JSON text into the template's state format; returns dst."""
    import zlib
    fmt, _ = decode_state(template)
    if fmt == "xml":
        return juce_vstpreset(template, text, dst)
    if fmt != "json":
        raise ValueError("opaque state: not editable")
    b = open(template, "rb").read()
    raw = text.encode("utf-8"); z = zlib.compress(raw)
    comp = struct.pack("<IIII", 0x00688ADE, 4, len(z) + 4, len(raw)) + z
    with open(dst, "wb") as f:
        f.write(b[:40] + struct.pack("<Q", 48 + len(comp)) + comp + b"List" + struct.pack("<I", 2)
                + b"Comp" + struct.pack("<QQ", 48, len(comp)) + b"Cont" + struct.pack("<QQ", 48 + len(comp), 0))
    return dst


def juce_vstpreset(template, xml, dst):
    """Write a .vstpreset for a JUCE plugin by copying a real saved state (`template`, e.g. Bitwig's
    plugin-states/<id>.vstpreset) and swapping its XML. JUCE state = b'VC2!' + u32 len + xml + private-data tail;
    a bare XML state crashes the plugin host."""
    b = open(template, "rb").read()
    if b[:4] != b"VST3" or b[48:52] != b"VC2!":
        raise ValueError(f"not a JUCE VST3 state: {template}")
    lst = struct.unpack("<Q", b[40:48])[0]
    comp = b[48:lst]; n = struct.unpack("<I", comp[4:8])[0]
    xml = xml.encode("utf-8") if isinstance(xml, str) else xml
    new = b"VC2!" + struct.pack("<I", len(xml)) + xml + comp[8 + n:]
    with open(dst, "wb") as f:
        f.write(b[:40] + struct.pack("<Q", 48 + len(new)) + new + b"List" + struct.pack("<I", 2)
                + b"Comp" + struct.pack("<QQ", 48, len(new)) + b"Cont" + struct.pack("<QQ", 48 + len(new), 0))
    return dst
