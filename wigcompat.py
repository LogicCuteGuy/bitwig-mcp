"""WigAI-compatible call() on top of Bitwig MCP, so old scripts (orchestral-mix-bitwig) keep working.

    from wigcompat import call
    call("set_track", track_name="Flute", volume_db=-3)

Covers the WigAI tools those scripts use. Device params are Bitwig's direct parameters (normalised 0-1).
"""
import json, os, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from server import bitwig, read_project, BITWIG_DIR

SETTLE = 0.15  # seconds for Bitwig to publish values after a selection change


def E(*exprs):
    res = bitwig("eval", list(exprs), 0)
    for x, r in zip(exprs, res):
        if isinstance(r, dict) and set(r) == {"error"}:
            raise RuntimeError(f"{x}: {r['error']}")
    return res


def q(s):
    return json.dumps(s)


def T(name):
    return f"track({q(name)})"


def track_index(name):
    names = E(*[f"tracks[{i}].name()" for i in range(E("tracks.itemCount()")[0])])
    for i, n in enumerate(names):
        if n and n.lower() == name.lower():
            return i
    raise ValueError(f"no track named {name!r}")


# ---- mixer ------------------------------------------------------------------------------------------

def db_to_norm(db):  # Bitwig fader: amplitude = 2 * n^3  (n = 0.7937 -> 0 dB, n = 1 -> +6 dB)
    return 0.0 if db <= -120 else min(1.0, (10 ** (db / 20) / 2) ** (1 / 3))


def get_track_mixer(track_name):
    t = T(track_name)
    vol, pan, mute, solo, n = E(f"{t}.volume()", f"{t}.pan()", f"{t}.mute()", f"{t}.solo()", f"{t}.sendBank().itemCount()")
    sends = E(*[f"{t}.sendBank()[{i}]" for i in range(n)]) if n else []
    names = E(*[f"{t}.sendBank()[{i}].name()" for i in range(n)]) if n else []
    en = E(*[f"{t}.sendBank()[{i}].isEnabled()" for i in range(n)]) if n else []
    return {"volume": vol["value"], "volume_display": vol["display"], "pan": pan["value"] * 2 - 1, "pan_display": pan["display"],
            "mute": mute, "solo": solo,
            "sends": [{"index": i, "name": nm, "volume": s["value"], "display": s["display"], "enabled": e}
                      for i, (s, nm, e) in enumerate(zip(sends, names, en))]}


def set_track(track_name, volume_db=None, pan=None, mute=None, solo=None, volume=None):
    t, ex = T(track_name), []
    if volume_db is not None: ex.append(f"{t}.volume().set({db_to_norm(volume_db)})")
    if volume is not None: ex.append(f"{t}.volume().set({volume})")
    if pan is not None: ex.append(f"{t}.pan().set({(pan + 1) / 2})")
    if mute is not None: ex.append(f"{t}.mute().set({q(mute)})")
    if solo is not None: ex.append(f"{t}.solo().set({q(solo)})")
    E(*ex)
    return get_track_mixer(track_name)


def set_send(track_name, send_index, value, enabled=None):
    s = f"{T(track_name)}.sendBank()[{send_index}]"
    E(f"{s}.set({value})", *([f"{s}.isEnabled().set({q(enabled)})"] if enabled is not None else []))
    return {"send_index": send_index, "value": value}


def get_levels():
    n = E("tracks.itemCount()")[0]
    names = E(*[f"tracks[{i}].name()" for i in range(n)])
    m = E("meters")[0]
    z = {"peak": 0.0, "rms": 0.0}
    return {"tracks": [{"track_index": i, "name": nm, **m.get(f"track{i}", z)} for i, nm in enumerate(names)],
            "master": m.get("master", z)}


def play_notes(track_name, notes):
    t = T(track_name)
    E(*[f"{t}.sendMidi(144, {n['pitch']}, {n.get('velocity', 100)})" for n in notes])
    for n in notes:  # note-off later, without blocking the caller
        threading.Timer(n.get("duration_ms", 500) / 1000, E, [f"{t}.sendMidi(128, {n['pitch']}, 0)"]).start()
    return {"played": len(notes)}


# ---- transport --------------------------------------------------------------------------------------

def set_transport(loop=None, position_beats=None, tempo=None):
    ex = []
    if loop is not None: ex.append(f"transport.isArrangerLoopEnabled().set({q(loop)})")
    if position_beats is not None: ex += [f"transport.playStartPosition().set({position_beats})", "transport.jumpToPlayStartPosition()"]
    if tempo is not None: ex.append(f"transport.tempo().value().setRaw({tempo})")
    E(*ex)
    return {}


# ---- devices ----------------------------------------------------------------------------------------

_uuids = None


def bitwig_device_uuid(name):
    """Built-in device name -> id, read from Bitwig's Library/device-settings/<id>/Default.bwpreset."""
    global _uuids
    if _uuids is None:
        _uuids, root = {}, os.path.join(BITWIG_DIR, "Library", "device-settings")
        for u in os.listdir(root):
            p = os.path.join(root, u, "Default.bwpreset")
            if os.path.isfile(p):
                st = read_project(p)["strings"]
                if u in st and st.index(u) + 1 < len(st):
                    _uuids[st[st.index(u) + 1].lower()] = u
    try:
        return _uuids[name.lower()]
    except KeyError:
        raise ValueError(f"unknown Bitwig device {name!r}") from None


def list_devices_on_track(track_name):
    i = track_index(track_name)
    items = bitwig("eval", [f"trackDevices[{i}]"], 1)[0].get("items", [])
    return [{"index": d["index"], "name": d.get("name"), "enabled": d.get("isEnabled"), "plugin": d.get("isPlugin")} for d in items]


def select(track_name, device_index, chain=None, chain_device_index=None):
    """Put the cursor device on a top-level device, or on device k inside a container slot (e.g. Chain's "CHAIN")."""
    i = track_index(track_name)
    E(f'cursorDevice.selectDevice({{"$":"trackDevices[{i}][{device_index}]"}})')
    time.sleep(SETTLE)
    if chain is not None:
        E(f"cursorDevice.selectFirstInSlot({q(chain)})")
        time.sleep(SETTLE)
        for _ in range(chain_device_index or 0):
            E("cursorDevice.selectNext()")
            time.sleep(SETTLE)
    time.sleep(SETTLE)


def remote_pages():
    """Every remote-control page of the cursor device: WigAI's short names ("St. Width", "5 Mode", "R. Time")."""
    n = E("remote.pageCount()")[0] or 0
    out = []
    for pg in range(n):
        E(f"remote.selectedPageIndex().set({pg})")
        time.sleep(SETTLE)
        vals = E(*[f"remote.getParameter({k})" for k in range(8)])
        out.append([{"page": pg, "slot": k, **v} for k, v in enumerate(vals) if isinstance(v, dict) and v.get("name")])
    return out


def get_device_parameters(track_name, device_index, chain=None, chain_device_index=None):
    select(track_name, device_index, chain, chain_device_index)
    name, params = E("cursorDevice.name()", "params")
    pages = [{"parameters": [{"id": k, **v} for k, v in params.items()]}]
    return {"device_name": name, "pages": pages + [{"remote_page": i, "parameters": pg} for i, pg in enumerate(remote_pages())]}


def set_device_parameters(track_name, device_index, parameters, chain=None, chain_device_index=None, verify=True):
    """Names match the device's full parameter names, else its remote-control names (as WigAI used)."""
    select(track_name, device_index, chain, chain_device_index)
    params = E("params")[0]
    by_name = {v.get("name", "").lower(): k for k, v in params.items()}
    remote = None
    done = []
    for p in parameters:
        key = p["name"].lower()
        if key in by_name:
            E(f"cursorDevice.setDirectParameterValueNormalized({q(by_name[key])}, {p['value']}, 1)")
            done.append((p["name"], f"params"))
            continue
        if remote is None:
            remote = {x["name"].lower(): x for pg in remote_pages() for x in pg}
        r = remote.get(key)
        if r is None:
            raise ValueError(f"no parameter {p['name']!r}; has: {sorted(v.get('name') for v in params.values())} "
                             f"+ remote {sorted(x['name'] for x in remote.values())}")
        E(f"remote.selectedPageIndex().set({r['page']})")
        time.sleep(SETTLE)
        E(f"remote.getParameter({r['slot']}).set({p['value']})")
        done.append((p["name"], r))
    if not verify:
        return {"set": len(done)}
    time.sleep(SETTLE)
    now, out = E("params")[0], []
    for name, where in done:
        if where == "params":
            v = now[by_name[name.lower()]]
        else:
            E(f"remote.selectedPageIndex().set({where['page']})"); time.sleep(SETTLE)
            v = E(f"remote.getParameter({where['slot']})")[0]
        out.append({"name": name, "value": v.get("value"), "display": v.get("display")})
    return {"parameters": out}


def changed(track_name, before, timeout=3.0):
    """Poll until the track's device count differs from before (Bitwig publishes device changes asynchronously)."""
    end = time.time() + timeout
    while True:
        devs = list_devices_on_track(track_name)
        if len(devs) != before or time.time() > end:
            return devs
        time.sleep(0.1)


def insertion_point(track_name, position, device_index, chain):
    if chain is not None:  # inside a container: select it, aim the cursor slot at the named slot
        select(track_name, device_index)
        E(f"cursorDevice.getCursorSlot().selectSlot({q(chain)})")
        time.sleep(SETTLE)
        return "cursorDevice.getCursorSlot().endOfDeviceChainInsertionPoint()" if position == "end" else \
            "cursorDevice.getCursorSlot().startOfDeviceChainInsertionPoint()"
    return f"{T(track_name)}.{'endOf' if position == 'end' else 'startOf'}DeviceChainInsertionPoint()"


def insert_device(track_name, bitwig_device=None, vst3_id=None, clap_id=None, file=None, position="end", device_index=None, chain=None):
    n0 = len(list_devices_on_track(track_name))
    ip = insertion_point(track_name, position, device_index, chain)
    if bitwig_device: E(f"{ip}.insertBitwigDevice({q(bitwig_device_uuid(bitwig_device))})")
    elif vst3_id: E(f"{ip}.insertVST3Device({q(vst3_id)})")
    elif clap_id: E(f"{ip}.insertCLAPDevice({q(clap_id)})")
    elif file: E(f"{ip}.insertFile({q(file)})")
    else: raise ValueError("give bitwig_device, vst3_id, clap_id or file")
    if chain is not None:  # top-level count does not change: give the container time to fill
        time.sleep(0.5)
        return {"devices": list_devices_on_track(track_name)}
    return {"devices": changed(track_name, n0)}


def delete_device(track_name, device_index):
    n0 = len(list_devices_on_track(track_name))
    E(f"trackDevices[{track_index(track_name)}][{device_index}].deleteObject()")
    return {"devices": changed(track_name, n0)}


def copy_device(from_track_name, from_device_index, to_track_name, position="end"):
    n0 = len(list_devices_on_track(to_track_name))
    src = f"trackDevices[{track_index(from_track_name)}][{from_device_index}]"
    E(f'{T(to_track_name)}.{"endOf" if position == "end" else "startOf"}DeviceChainInsertionPoint().copyDevices({{"$":"{src}"}})')
    return {"devices": changed(to_track_name, n0)}


def get_device_chains(track_name, device_index, chain="CHAIN"):
    select(track_name, device_index, chain, 0)
    sib = bitwig("eval", ["siblings"], 1)[0].get("items", [])
    return {"chains": [{"name": chain, "devices": [{"index": d["index"], "name": d.get("name")} for d in sib]}]}


def get_track_details(track_name):
    return get_track_mixer(track_name)


TOOLS = {
    "get_levels": get_levels, "get_track_mixer": get_track_mixer, "get_track_details": get_track_details,
    "set_track": set_track, "set_send": set_send, "play_notes": play_notes,
    "transport_start": lambda: E("transport.play()") and {}, "transport_stop": lambda: E("transport.stop()") and {},
    "set_transport": set_transport, "list_devices_on_track": list_devices_on_track,
    "get_device_parameters": get_device_parameters, "set_device_parameters": set_device_parameters,
    "insert_device": insert_device, "delete_device": delete_device, "copy_device": copy_device,
    "get_device_chains": get_device_chains,
}


def call(tool, **a):
    if tool not in TOOLS:
        raise ValueError(f"wigcompat has no {tool!r}; use server.bitwig('eval', [...]) directly")
    return TOOLS[tool](**a)


if __name__ == "__main__":
    # self-check against the open project (read-only)
    assert abs(db_to_norm(0) - 0.7937) < 1e-3 and abs(db_to_norm(6.0206) - 1) < 1e-3
    lv = call("get_levels"); print("tracks:", [t["name"] for t in lv["tracks"]], "master", lv["master"])
    t0 = lv["tracks"][0]["name"]; print("mixer", t0, call("get_track_mixer", track_name=t0))
    print("devices", call("list_devices_on_track", track_name=t0))
    print("uuid EQ-5:", bitwig_device_uuid("EQ-5"), "Tool:", bitwig_device_uuid("Tool"), "Chain:", bitwig_device_uuid("Chain"))
