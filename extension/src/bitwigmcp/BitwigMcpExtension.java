package bitwigmcp;

import com.bitwig.extension.controller.ControllerExtension;
import com.bitwig.extension.controller.ControllerExtensionDefinition;
import com.bitwig.extension.controller.api.*;

import java.lang.reflect.*;
import com.bitwig.extension.controller.api.Parameter;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.*;

/**
 * Exposes the whole Bitwig controller API over a TCP socket (port 8417, 4-byte length-prefixed JSON).
 * Requests run on the controller thread (RemoteConnection callbacks), so no locking is needed.
 * Request: {"id":1,"op":"eval"|"describe","exprs":["tracks.getItemAt(0).volume().set(0.5)"],"depth":2}
 */
public class BitwigMcpExtension extends ControllerExtension {
    // ponytail: fixed bank sizes, everything is subscribed at init; raise if projects are bigger.
    static final int PORT = 8417, TRACKS = 128, SENDS = 16, SCENES = 16, DEVICES = 16, LAYERS = 16, REMOTE = 8;

    final Map<String, Object> roots = new LinkedHashMap<>();
    final Map<String, Map<String, Object>> params = new LinkedHashMap<>();
    final Map<String, Object> meters = new LinkedHashMap<>();
    final Map<String, NoteStep> launcherNotes = new TreeMap<>(), arrangerNotes = new TreeMap<>();
    final List<RemoteConnection> conns = new ArrayList<>();
    DirectParameterValueDisplayObserver displayObs;
    ControllerHost host;

    protected BitwigMcpExtension(ControllerExtensionDefinition def, ControllerHost host) { super(def, host); }

    @Override public void init() {
        host = (ControllerHost) getHost();
        Application app = host.createApplication();
        TrackBank tracks = host.createTrackBank(TRACKS, SENDS, SCENES, true);
        TrackBank fx = host.createEffectTrackBank(SENDS, SCENES);
        MasterTrack master = host.createMasterTrack(SCENES);
        CursorTrack cursorTrack = host.createCursorTrack("MCP", "MCP", SENDS, SCENES, true);
        PinnableCursorDevice cursorDevice = cursorTrack.createCursorDevice("MCP", "MCP", 0, CursorDeviceFollowMode.FOLLOW_SELECTION);
        Clip clip = host.createLauncherCursorClip(4096, 128), aclip = host.createArrangerCursorClip(4096, 128);

        roots.put("host", host);
        roots.put("app", app);
        roots.put("transport", host.createTransport());
        roots.put("arranger", host.createArranger());
        roots.put("mixer", host.createMixer());
        roots.put("groove", host.createGroove());
        roots.put("project", host.getProject());
        roots.put("detail", host.createDetailEditor());
        roots.put("tracks", tracks);
        roots.put("fx", fx);
        roots.put("master", master);
        roots.put("scenes", tracks.sceneBank());
        roots.put("cursorTrack", cursorTrack);
        roots.put("cursorDevice", cursorDevice);
        roots.put("remote", cursorDevice.createCursorRemoteControlsPage(REMOTE));
        roots.put("devices", cursorTrack.createDeviceBank(DEVICES));
        roots.put("layers", cursorDevice.createLayerBank(LAYERS));
        roots.put("drumPads", cursorDevice.createDrumPadBank(LAYERS));
        roots.put("siblings", cursorDevice.createSiblingsDeviceBank(DEVICES));
        roots.put("clip", clip);
        roots.put("aclip", aclip);
        roots.put("browser", host.createPopupBrowser());
        roots.put("lastClicked", host.createLastClickedParameter("MCP", "MCP"));
        roots.put("params", params);
        roots.put("meters", meters);
        roots.put("notes", launcherNotes);
        roots.put("arrangerNotes", arrangerNotes);

        // Per-track device banks so every track's devices are readable without moving the cursor.
        List<Object> trackDevices = new ArrayList<>();
        for (int i = 0; i < TRACKS; i++) {
            Track t = (Track) tracks.getItemAt(i);
            trackDevices.add(t.createDeviceBank(DEVICES));
            final String key = "track" + i;
            meter(t, key);
        }
        for (int i = 0; i < SENDS; i++) meter((Track) fx.getItemAt(i), "fx" + i);
        meter(master, "master");
        roots.put("trackDevices", trackDevices);

        // Every parameter of the selected device, not only its 8 remote controls.
        cursorDevice.addDirectParameterIdObserver(o -> {
            String[] ids = (String[]) o;
            params.keySet().retainAll(Arrays.asList(ids));
            for (String id : ids) params.computeIfAbsent(id, k -> new LinkedHashMap<>());
            if (displayObs != null) displayObs.setObservedParameterIds(ids);
        });
        cursorDevice.addDirectParameterNameObserver(64, (id, n) -> p(id).put("name", n));
        cursorDevice.addDirectParameterNormalizedValueObserver((id, v) -> p(id).put("value", v));
        displayObs = cursorDevice.addDirectParameterValueDisplayObserver(32, (id, d) -> p(id).put("display", d));

        clip.addNoteStepObserver(s -> noteChanged(launcherNotes, s));
        aclip.addNoteStepObserver(s -> noteChanged(arrangerNotes, s));

        for (Object r : new ArrayList<>(roots.values())) subscribeAll(r, 0, Collections.newSetFromMap(new IdentityHashMap<>()));
        subscribeAll(trackDevices, 0, Collections.newSetFromMap(new IdentityHashMap<>()));

        host.createRemoteConnection("Bitwig MCP", PORT).setClientConnectCallback(c -> {
            conns.add(c);
            c.setDisconnectCallback(() -> conns.remove(c));
            c.setReceiveCallback(data -> {
                // Bitwig strips the length prefix on receive but does not add one on send: frame replies ourselves.
                byte[] out = handle(new String(data, StandardCharsets.UTF_8)).getBytes(StandardCharsets.UTF_8);
                c.send(ByteBuffer.allocate(4 + out.length).putInt(out.length).put(out).array());
            });
        });
        host.println("Bitwig MCP listening on port " + PORT);
    }

    /** Peak and RMS meter, 0..1 of Bitwig's meter scale (not dB). */
    void meter(Track t, String key) {
        @SuppressWarnings("unchecked") Map<String, Object> m = (Map<String, Object>) meters.computeIfAbsent(key, k -> new LinkedHashMap<>(Map.of("peak", 0.0, "rms", 0.0)));
        t.addVuMeterObserver(1024, -1, true, v -> m.put("peak", v / 1023.0));
        t.addVuMeterObserver(1024, -1, false, v -> m.put("rms", v / 1023.0));
    }

    Map<String, Object> p(String id) { return params.computeIfAbsent(id, k -> new LinkedHashMap<>()); }

    static void noteChanged(Map<String, NoteStep> m, NoteStep s) {
        String k = String.format("%06d:%03d:%02d", s.x(), s.y(), s.channel());
        if (String.valueOf(s.state()).equals("NoteOn")) m.put(k, s); else m.remove(k);
    }

    @Override public void exit() { for (RemoteConnection c : new ArrayList<>(conns)) c.disconnect(); }
    @Override public void flush() {}

    // ---------------------------------------------------------------- request handling

    String handle(String text) {
        Map<String, Object> res = new LinkedHashMap<>();
        try {
            @SuppressWarnings("unchecked") Map<String, Object> req = (Map<String, Object>) Json.parse(text);
            res.put("id", req.get("id"));
            String op = String.valueOf(req.getOrDefault("op", "eval"));
            int depth = req.get("depth") instanceof Number n ? n.intValue() : 1;
            List<Object> out = new ArrayList<>();
            for (Object e : (List<?>) req.get("exprs")) {
                try {
                    Object v = eval((String) e);
                    out.add(op.equals("describe") ? describe(v) : ser(v, depth));
                } catch (Throwable t) {
                    Throwable c = t instanceof InvocationTargetException ite && ite.getCause() != null ? ite.getCause() : t;
                    out.add(Map.of("error", c.getClass().getSimpleName() + ": " + c.getMessage()));
                }
            }
            res.put("results", out);
        } catch (Throwable t) {
            res.put("error", t.toString());
        }
        host.requestFlush(); // set() values are only committed on a flush
        return Json.write(res);
    }

    // ---------------------------------------------------------------- expression evaluator
    // expr := segment ('.' segment)*   segment := name | name(jsonArgs) | [index]
    // Args are JSON values; {"$":"expr"} passes the result of another expression (e.g. a Track).

    // Internals (Bitwig's own Java objects, not just the API):
    //   obj.@field  any field (private too)      obj.!method(args)  any method (private/static too)
    //   obj.@@      all fields with values        obj.!!             all method signatures
    //   cls("a.b.C") a class (static members via @/!)   $name = expr  /  $name   variables
    final Map<String, Object> vars = new HashMap<>();

    Object eval(String src) throws Exception {
        java.util.regex.Matcher as = java.util.regex.Pattern.compile("^\\s*\\$(\\w+)\\s*=(?!=)(.*)$", java.util.regex.Pattern.DOTALL).matcher(src);
        if (as.matches()) { Object v = eval(as.group(2)); vars.put(as.group(1), v); return v; }
        Parser p = new Parser(src);
        Object cur = null;
        boolean first = true;
        p.ws();
        if (p.peek() == '$') { p.i++; String n = p.ident(); if (!vars.containsKey(n)) throw new IllegalArgumentException("no variable $" + n); cur = vars.get(n); first = false; }
        while (!p.end()) {
            if (!first) { if (p.peek() == '[') { } else p.expect('.'); }
            if (p.peek() == '[') { p.i++; int idx = ((Number) p.json()).intValue(); p.expect(']'); cur = index(cur, idx); first = false; continue; }
            if (!first && p.peek() == ':') {  // model members by stable name: obj.:title  obj.::
                p.i++;
                if (!p.end() && p.peek() == ':') { p.i++; cur = Model.dump(cur); continue; }
                if (!p.end() && p.peek() == '?') { p.i++; cur = Model.commands(cur); continue; }
                String mn = p.ident();
                if (!p.end() && p.peek() == '(') {
                    p.i++; List<Object> margs = new ArrayList<>(); p.ws();
                    if (p.peek() != ')') { do { p.ws(); margs.add(p.json()); p.ws(); } while (p.peek() == ',' && p.i++ >= 0); }
                    p.expect(')');
                    cur = Model.call(this, cur, mn, margs);
                } else cur = Model.get(cur, mn);
                continue;
            }
            if (!first && (p.peek() == '@' || p.peek() == '!')) {
                char kind = p.peek(); p.i++;
                if (!p.end() && p.peek() == kind) { p.i++; cur = kind == '@' ? Raw.fields(cur) : Raw.methods(cur); continue; }
                String name = p.ident();
                if (kind == '@') { cur = Raw.field(cur, name); continue; }
                List<Object> args = new ArrayList<>();
                p.expect('('); p.ws();
                if (p.peek() != ')') { do { p.ws(); args.add(p.json()); p.ws(); } while (p.peek() == ',' && p.i++ >= 0); }
                p.expect(')');
                cur = Raw.call(this, cur, name, args);
                continue;
            }
            String name = p.ident();
            List<Object> args = null;
            if (!p.end() && p.peek() == '(') { p.i++; args = new ArrayList<>(); p.ws();
                if (p.peek() != ')') { do { p.ws(); args.add(p.json()); p.ws(); } while (p.peek() == ',' && p.i++ >= 0); }
                p.expect(')'); }
            cur = first ? root(name, args) : invoke(cur, name, args == null ? List.of() : args);
            first = false;
        }
        return cur;
    }

    Object root(String name, List<Object> args) throws Exception {
        if (args == null && roots.containsKey(name)) return roots.get(name);
        if (name.equals("track")) return findByName((Bank) roots.get("tracks"), (String) args.get(0));
        if (name.equals("fxTrack")) return findByName((Bank) roots.get("fx"), (String) args.get(0));
        if (name.equals("action")) return ((Application) roots.get("app")).getAction((String) args.get(0));
        if (name.equals("roots")) return new ArrayList<>(roots.keySet());
        if (name.equals("writes")) return Model.drain();
        if (name.equals("copy_props")) {  // copy_props({"$":src}, {"$":dst}): deep-copy settings, one undo step
            Object src = eval((String) ((Map<?, ?>) args.get(0)).get("$")), dst = eval((String) ((Map<?, ?>) args.get(1)).get("$"));
            return Model.copy(this, src, dst);
        }
        if (name.equals("tx")) {  // tx(["expr", ...]): run raw expressions inside one undoable transaction
            List<?> ex = (List<?>) args.get(0);
            return Model.write(this, "tx" + ex, () -> { Object r = null; for (Object e : ex) r = eval((String) e); return r; });
        }
        if (name.equals("sink")) return new Sink(host.getClass().getClassLoader(), (String) args.get(0));  // render receiver: .@proxy, .@state
        if (name.equals("ui")) {  // ui(["expr", ...]): run on Bitwig's GUI event thread WITHOUT an undo transaction (open/close/switch projects)
            List<?> ex = (List<?>) args.get(0);
            Object app = Class.forName("com.bitwig.flt.app.Wfd", true, host.getClass().getClassLoader()).getMethod("AuQ").invoke(null);
            int id = Model.uiId();
            Runnable r = () -> Model.logResult(id, "ui" + ex, () -> { Object v = null; for (Object e : ex) v = eval((String) e); return v; });
            Raw.call(null, app, "asyncExec", List.of(new Model.Ref(r)));
            return Map.of("queued", id);
        }
        if (name.equals("cls"))return Class.forName((String) args.get(0), true, host.getClass().getClassLoader());
        throw new IllegalArgumentException("unknown root '" + name + "'. roots: " + roots.keySet() + ", track(name), fxTrack(name), action(id)");
    }

    static Object findByName(Bank bank, String n) {
        Object loose = null;  // exact (case-sensitive) name wins: "Bass" track vs "BASS" group
        for (int i = 0; i < bank.getSizeOfBank(); i++) {
            ObjectProxy o = bank.getItemAt(i);
            if (!o.exists().get()) continue;
            String name = ((Channel) o).name().get();
            if (n.equals(name)) return o;
            if (loose == null && n.equalsIgnoreCase(name)) loose = o;
        }
        if (loose != null) return loose;
        throw new IllegalArgumentException("no track named '" + n + "'");
    }

    static Object index(Object cur, int i) {
        if (cur instanceof Bank b) return b.getItemAt(i);
        if (cur instanceof RemoteControlsPage rc) return rc.getParameter(i);
        if (cur instanceof List<?> l) return l.get(i);
        if (cur != null && cur.getClass().isArray()) return Array.get(cur, i);
        throw new IllegalArgumentException("cannot index " + typeName(cur));
    }

    Object invoke(Object target, String name, List<Object> args) throws Exception {
        if (target instanceof Map<?, ?> m && args.isEmpty() && m.containsKey(name)) return m.get(name);
        // From a remote-socket callback Bitwig ignores set(x) on parameters; setImmediately(x) is applied.
        if (name.equals("set") && args.size() == 1 && args.get(0) instanceof Number && target instanceof SettableRangedValue)
            name = "setImmediately";
        List<Method> cands = new ArrayList<>();
        // Public extension API first: Bitwig's internal impl classes have same-named methods with other meanings.
        for (Class<?> itf : allInterfaces(target.getClass()))
            if (itf.getName().startsWith("com.bitwig.extension."))
                for (Method m : itf.getMethods())
                    if (m.getName().equals(name) && m.getParameterCount() == args.size() && !cands.contains(m)) cands.add(m);
        if (cands.isEmpty() || target instanceof Map || target instanceof List)
            for (Method m : target.getClass().getMethods())
                if (m.getName().equals(name) && m.getParameterCount() == args.size()) cands.add(m);
        // exact-ish types first: double for decimals, int/long for integers
        cands.sort(Comparator.comparingInt(m -> score(m, args)));
        Exception last = null;
        for (Method m : cands) {
            Object[] conv = new Object[args.size()];
            try {
                for (int k = 0; k < conv.length; k++) conv[k] = convert(args.get(k), m.getParameterTypes()[k]);
            } catch (Exception e) { last = e; continue; }
            m = publicVersion(m);
            if (!Modifier.isPublic(m.getDeclaringClass().getModifiers()) || !Modifier.isPublic(m.getModifiers())) m.setAccessible(true);
            Object r = m.invoke(target, conv);
            return m.getReturnType() == void.class ? "ok" : r;
        }
        throw new IllegalArgumentException("no method " + name + "/" + args.size() + " on " + typeName(target)
                + (last != null ? " (" + last.getMessage() + ")" : "") + ". Use describe to list methods.");
    }

    /** Same method declared on a public interface/superclass (JDK private classes like Collections$Unmodifiable*). */
    static Method publicVersion(Method m) {
        if (Modifier.isPublic(m.getDeclaringClass().getModifiers())) return m;
        Deque<Class<?>> q = new ArrayDeque<>(List.of(m.getDeclaringClass()));
        Set<Class<?>> seen = new HashSet<>();
        while (!q.isEmpty()) {
            Class<?> c = q.poll();
            if (c == null || !seen.add(c)) continue;
            if (Modifier.isPublic(c.getModifiers()))
                try { return c.getMethod(m.getName(), m.getParameterTypes()); } catch (NoSuchMethodException ignored) {}
            if (c.getSuperclass() != null) q.add(c.getSuperclass());
            q.addAll(List.of(c.getInterfaces()));
        }
        return m;
    }

    static int score(Method m, List<Object> args) {
        int s = 0;
        for (int k = 0; k < args.size(); k++) {
            Class<?> t = m.getParameterTypes()[k]; Object v = args.get(k);
            if (v instanceof Double) s += (t == double.class || t == Double.class) ? 0 : t == Number.class ? 1 : 3;
            else if (v instanceof Long) s += (t == int.class || t == long.class) ? 0 : (t == double.class || t == Number.class) ? 1 : 3;
        }
        return s;
    }

    Object convert(Object v, Class<?> t) throws Exception {
        if (v instanceof Map<?, ?> m && m.containsKey("$")) v = eval((String) m.get("$"));
        if (v == null) { if (t.isPrimitive()) throw new IllegalArgumentException("null for " + t); return null; }
        boolean integral = v instanceof Long || v instanceof Integer;  // 0.7 must never pick an int overload
        if ((t == int.class || t == Integer.class) && integral) return ((Number) v).intValue();
        if ((t == long.class || t == Long.class) && integral) return ((Number) v).longValue();
        if (t == double.class || t == Double.class) return ((Number) v).doubleValue();
        if (t == float.class || t == Float.class) return ((Number) v).floatValue();
        if (t == Number.class) return v;
        if (t == boolean.class || t == Boolean.class) return (Boolean) v;
        if (t == String.class) return (String) v;
        if (t == UUID.class) return UUID.fromString((String) v);
        if (t == java.io.File.class) return new java.io.File((String) v);
        if (t.isEnum()) for (Object c : t.getEnumConstants()) if (c.toString().equalsIgnoreCase((String) v)) return c;
        if (t == com.bitwig.extension.api.Color.class) {
            List<?> l = (List<?>) v;
            return com.bitwig.extension.api.Color.fromRGB(((Number) l.get(0)).doubleValue(), ((Number) l.get(1)).doubleValue(), ((Number) l.get(2)).doubleValue());
        }
        if (t.isArray() && !(v instanceof List)) v = List.of(v); // varargs given one value, e.g. copyDevices(device)
        if (t.isArray() && v instanceof List<?> l) {
            Object a = Array.newInstance(t.getComponentType(), l.size());
            for (int i = 0; i < l.size(); i++) Array.set(a, i, convert(l.get(i), t.getComponentType()));
            return a;
        }
        if (t.isInstance(v)) return v;
        throw new IllegalArgumentException("cannot convert " + v + " to " + t.getSimpleName());
    }

    // ---------------------------------------------------------------- reflection: subscribe / serialize / describe

    static final String[] SIDE_EFFECT = {"create", "add", "insert", "select", "duplicate", "delete", "remove", "make", "show",
            "toggle", "invoke", "browse", "replace", "set", "inc", "reset", "launch", "stop", "record", "return", "play",
            "scroll", "copy", "paste", "move", "clear", "begin", "end", "undo", "redo", "navigate", "restart", "load",
            "request", "schedule", "println", "errorln", "connect", "send", "define", "use", "subscribe", "unsubscribe",
            "activate", "deactivate", "enter", "escape", "zoom", "focus", "next", "previous", "tap", "jump", "rewind",
            "fastForward", "continue", "restore", "quantize", "transpose", "deselect", "hide", "start", "commit", "cancel",
            "switch", "rename", "cut", "bounce", "freeze", "unfreeze", "explode", "consolidate", "split", "join", "update",
            "apply", "trigger", "press", "release", "edit", "open", "close", "pin", "unpin", "solo", "mute", "arm", "lock"};

    static boolean isGetter(Method m) {
        if (m.getParameterCount() != 0 || m.getReturnType() == void.class || Modifier.isStatic(m.getModifiers())) return false;
        if (m.isAnnotationPresent(Deprecated.class)) return false;
        String n = m.getName();
        if (n.equals("getClass") || n.equals("hashCode") || n.equals("toString") || n.equals("clone")) return false;
        for (String s : SIDE_EFFECT) if (n.startsWith(s) && (n.length() == s.length() || !Character.isLowerCase(n.charAt(s.length())))) {
            // allow state accessors that happen to share a prefix, e.g. mute(), arm(), sendBank(), startOfDeviceChain...
            Class<?> r = m.getReturnType();
            boolean creates = s.equals("create") || s.equals("add") || s.equals("insert") || s.equals("duplicate")
                    || s.equals("delete") || s.equals("remove") || s.equals("make");
            if (creates || !(Value.class.isAssignableFrom(r) || ObjectProxy.class.isAssignableFrom(r))) return false;
        }
        return true;
    }

    static boolean isApi(Class<?> c) { return c.getName().startsWith("com.bitwig."); }

    static List<Method> getters(Object o) {
        List<Method> out = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        for (Class<?> itf : allInterfaces(o.getClass()))
            for (Method m : itf.getMethods())
                if (isGetter(m) && seen.add(m.getName())) out.add(m);
        out.sort(Comparator.comparing(Method::getName));
        return out;
    }

    static Set<Class<?>> allInterfaces(Class<?> c) {
        Set<Class<?>> s = new LinkedHashSet<>();
        for (Class<?> k = c; k != null; k = k.getSuperclass())
            for (Class<?> i : k.getInterfaces()) if (isApi(i)) collect(i, s);
        return s;
    }

    static void collect(Class<?> i, Set<Class<?>> s) { if (s.add(i)) for (Class<?> p : i.getInterfaces()) collect(p, s); }

    /** Mark every reachable Value interested so it can be read later (only allowed during init). */
    static void subscribeAll(Object o, int depth, Set<Object> seen) {
        if (o == null || depth > 6 || !seen.add(o)) return;
        if (o instanceof List<?> l) { for (Object x : l) subscribeAll(x, depth, seen); return; }
        if (!isApi(o.getClass()) && allInterfaces(o.getClass()).isEmpty()) return;
        if (o instanceof Value v) try { v.markInterested(); } catch (Throwable ignored) {}
        if (o instanceof Bank b) for (int i = 0; i < b.getSizeOfBank(); i++) subscribeAll(b.getItemAt(i), depth + 1, seen);
        if (o instanceof RemoteControlsPage rc) for (int i = 0; i < rc.getParameterCount(); i++) subscribeAll(rc.getParameter(i), depth + 1, seen);
        for (Method m : getters(o)) {
            if (!isApi(m.getReturnType()) || m.getReturnType().isEnum()) continue;
            try { subscribeAll(m.invoke(o), depth + 1, seen); } catch (Throwable ignored) {}
        }
    }

    /** Turn any API object into JSON-able data; depth controls how far into sub-objects and banks it goes. */
    Object ser(Object o, int depth) {
        if (o == null || o instanceof String || o instanceof Number || o instanceof Boolean) return o;
        if (o instanceof Enum<?> e) return e.name();
        if (o instanceof UUID || o instanceof Character) return o.toString();
        if (o instanceof com.bitwig.extension.api.Color c) return String.format("#%02x%02x%02x", c.getRed255(), c.getGreen255(), c.getBlue255());
        if (o instanceof Action a) return Map.of("id", a.getId(), "name", String.valueOf(a.getName()), "category", a.getCategory() == null ? "" : a.getCategory().getName());
        if (o instanceof ActionCategory c) return Map.of("id", c.getId(), "name", c.getName());
        if (o.getClass().isArray()) { List<Object> l = new ArrayList<>(); for (int i = 0; i < Array.getLength(o); i++) l.add(ser(Array.get(o, i), depth)); return l; }
        if (o instanceof Collection<?> c) { List<Object> l = new ArrayList<>(); for (Object x : c) l.add(ser(x, depth)); return l; }
        if (o instanceof Map<?, ?> m) { Map<String, Object> r = new LinkedHashMap<>(); m.forEach((k, v) -> r.put(String.valueOf(k), ser(v, depth))); return r; }
        if (allInterfaces(o.getClass()).isEmpty()) return o.toString();

        if (o instanceof ObjectProxy p && !(o instanceof Bank)) try { if (!p.exists().get()) return null; } catch (Throwable ignored) {}
        if (o instanceof Value v && depth <= 0) return valueOf(v);
        if (depth <= 0) return "<" + typeName(o) + ">";

        Map<String, Object> r = new LinkedHashMap<>();
        if (o instanceof Value v) r.put("value", valueOf(v));
        for (Method m : getters(o)) {
            Class<?> rt = m.getReturnType();
            if (Bank.class.isAssignableFrom(rt) && depth < 2) continue;
            boolean simple = rt.isPrimitive() || rt == String.class || rt.isEnum() || Value.class.isAssignableFrom(rt);
            if (!simple && !isApi(rt)) continue;
            try {
                Object x = m.invoke(o);
                Object s = Value.class.isAssignableFrom(rt) && !(x instanceof Bank) && !(x instanceof Parameter) ? valueOf((Value) x) : ser(x, depth - 1);
                if (s != null && !(s instanceof String str && str.startsWith("<"))) r.put(m.getName(), s);
            } catch (Throwable ignored) {}
        }
        if (o instanceof Bank b) {
            List<Object> items = new ArrayList<>();
            for (int i = 0; i < b.getSizeOfBank(); i++) {
                Object it = ser(b.getItemAt(i), depth); // a bank is just a container: items get its depth
                if (it != null) { if (it instanceof Map<?, ?> mm) ((Map<String, Object>) mm).put("index", i); items.add(it); }
            }
            r.put("items", items);
        }
        return r;
    }

    static Object valueOf(Value v) {
        try {
            if (v instanceof Parameter p) return Map.of("name", p.name().get(), "value", p.get(), "display", p.displayedValue().get());
            if (v instanceof SettableRangedValue s) return Map.of("value", s.get(), "display", s.displayedValue().get());
            if (v instanceof ColorValue c) return String.format("#%02x%02x%02x", (int) (c.red() * 255), (int) (c.green() * 255), (int) (c.blue() * 255));
            for (String g : new String[]{"get", "getRaw"}) {
                try { Method m = v.getClass().getMethod(g); m.setAccessible(true); Object x = m.invoke(v);
                    if (x != null && x.getClass().isArray()) { List<Object> l = new ArrayList<>(); for (int i = 0; i < Array.getLength(x); i++) l.add(String.valueOf(Array.get(x, i))); return l; }
                    return x instanceof Enum<?> e ? e.name() : x;
                } catch (NoSuchMethodException ignored) {}
            }
            return "<" + typeName(v) + ">";
        } catch (Throwable t) {
            return "<unavailable>";
        }
    }

    static Object describe(Object o) {
        if (o == null) return null;
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("type", typeName(o));
        List<String> methods = new ArrayList<>();
        Set<String> seen = new TreeSet<>();
        Set<Class<?>> itfs = allInterfaces(o.getClass());
        for (Class<?> itf : itfs) for (Method m : itf.getMethods()) {
            if (Modifier.isStatic(m.getModifiers())) continue;
            StringBuilder sb = new StringBuilder(m.getName()).append('(');
            Class<?>[] ps = m.getParameterTypes();
            for (int i = 0; i < ps.length; i++) sb.append(i > 0 ? ", " : "").append(ps[i].getSimpleName());
            sb.append(") -> ").append(m.getReturnType().getSimpleName());
            if (m.isAnnotationPresent(Deprecated.class)) sb.append(" [deprecated]");
            seen.add(sb.toString());
        }
        methods.addAll(seen);
        r.put("interfaces", itfs.stream().map(Class::getSimpleName).toList());
        r.put("methods", methods);
        return r;
    }

    static String typeName(Object o) {
        if (o == null) return "null";
        Set<Class<?>> s = allInterfaces(o.getClass());
        return s.isEmpty() ? o.getClass().getSimpleName() : s.iterator().next().getSimpleName();
    }

    // ---------------------------------------------------------------- tiny parser + JSON

    static class Parser {
        final String s; int i;
        Parser(String s) { this.s = s.trim(); }
        boolean end() { ws(); return i >= s.length(); }
        char peek() { ws(); return s.charAt(i); }
        void ws() { while (i < s.length() && Character.isWhitespace(s.charAt(i))) i++; }
        void expect(char c) { ws(); if (i >= s.length() || s.charAt(i) != c) throw new IllegalArgumentException("expected '" + c + "' at " + i + " in: " + s); i++; }
        String ident() { ws(); int st = i; while (i < s.length() && (Character.isJavaIdentifierPart(s.charAt(i)))) i++;
            if (st == i) throw new IllegalArgumentException("expected name at " + i + " in: " + s); return s.substring(st, i); }
        Object json() { ws(); Json j = new Json(s, i); Object v = j.value(); i = j.i; return v; }
    }

    static class Json {
        final String s; int i;
        Json(String s, int i) { this.s = s; this.i = i; }
        static Object parse(String s) { Json j = new Json(s, 0); Object v = j.value(); return v; }
        void ws() { while (i < s.length() && Character.isWhitespace(s.charAt(i))) i++; }
        Object value() {
            ws();
            char c = s.charAt(i);
            if (c == '{') { i++; Map<String, Object> m = new LinkedHashMap<>(); ws();
                if (s.charAt(i) == '}') { i++; return m; }
                while (true) { ws(); String k = str(); ws(); i++; m.put(k, value()); ws(); if (s.charAt(i++) == '}') return m; } }
            if (c == '[') { i++; List<Object> l = new ArrayList<>(); ws();
                if (s.charAt(i) == ']') { i++; return l; }
                while (true) { l.add(value()); ws(); if (s.charAt(i++) == ']') return l; } }
            if (c == '"') return str();
            if (s.startsWith("true", i)) { i += 4; return true; }
            if (s.startsWith("false", i)) { i += 5; return false; }
            if (s.startsWith("null", i)) { i += 4; return null; }
            int st = i;
            while (i < s.length() && "+-0123456789.eE".indexOf(s.charAt(i)) >= 0) i++;
            String n = s.substring(st, i);
            if (n.isEmpty()) throw new IllegalArgumentException("bad JSON at " + st + " in: " + s);
            return n.contains(".") || n.contains("e") || n.contains("E") ? (Object) Double.parseDouble(n) : (Object) Long.parseLong(n);
        }
        String str() {
            StringBuilder b = new StringBuilder(); i++;
            while (true) {
                char c = s.charAt(i++);
                if (c == '"') return b.toString();
                if (c != '\\') { b.append(c); continue; }
                char e = s.charAt(i++);
                switch (e) {
                    case 'n' -> b.append('\n'); case 't' -> b.append('\t'); case 'r' -> b.append('\r');
                    case 'b' -> b.append('\b'); case 'f' -> b.append('\f');
                    case 'u' -> { b.append((char) Integer.parseInt(s.substring(i, i + 4), 16)); i += 4; }
                    default -> b.append(e);
                }
            }
        }
        static String write(Object o) { StringBuilder b = new StringBuilder(); w(o, b); return b.toString(); }
        static void w(Object o, StringBuilder b) {
            if (o == null) b.append("null");
            else if (o instanceof Double d && (d.isNaN() || d.isInfinite())) b.append("null");
            else if (o instanceof Number || o instanceof Boolean) b.append(o);
            else if (o instanceof Map<?, ?> m) { b.append('{'); boolean f = true;
                for (var e : m.entrySet()) { if (!f) b.append(','); f = false; w(String.valueOf(e.getKey()), b); b.append(':'); w(e.getValue(), b); }
                b.append('}'); }
            else if (o instanceof List<?> l) { b.append('['); for (int k = 0; k < l.size(); k++) { if (k > 0) b.append(','); w(l.get(k), b); } b.append(']'); }
            else { String s = o.toString(); b.append('"');
                for (char c : s.toCharArray()) {
                    if (c == '"' || c == '\\') b.append('\\').append(c);
                    else if (c < 0x20) b.append(String.format("\\u%04x", (int) c));
                    else b.append(c);
                }
                b.append('"'); }
        }
    }
}
