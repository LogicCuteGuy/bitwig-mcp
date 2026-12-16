package bitwigmcp;

import java.util.*;

/**
 * Bitwig's internal document model ("ramona") by stable member names (the names saved in .bwproject),
 * not obfuscated Java names. A model object's type lists member descriptors; each has a name, a getter
 * and (for properties) a setter; command members ("..._command", "select", "delete...") are invoked.
 */
final class Model {
    /** The model object behind an API proxy (track("X") etc.), or the object itself. */
    static Object of(Object o) throws Exception {
        if (o == null) return null;
        if (isModel(o)) return o;
        for (String f : new String[]{"mTarget"}) {
            try { Object t = Raw.field(o, f); if (t != null) { Object v = Raw.field(t, "v33"); if (isModel(v)) return v; } }
            catch (Exception ignored) {}
        }
        throw new IllegalArgumentException("not a model object: " + o.getClass().getName());
    }

    static boolean isModel(Object o) {
        for (Class<?> k = o == null ? null : o.getClass(); k != null; k = k.getSuperclass())
            if (k.getName().equals("com.bitwig.ramona.core.oJn")) return true;
        return false;
    }

    static String typeName(Object o) throws Exception { return String.valueOf(Raw.call(null, o, "M_", List.of())); }

    @SuppressWarnings("unchecked")
    static List<Object> members(Object o) throws Exception {
        return (List<Object>) Raw.call(null, Raw.call(null, o, "M_", List.of()), "qKA", List.of());
    }

    static String name(Object d) throws Exception { return String.valueOf(Raw.call(null, d, "VKP", List.of())); }
    static String kind(Object d) { return d.getClass().getSimpleName(); }
    static boolean isCommand(Object d) { return kind(d).equals("dec"); }

    static Object member(Object o, String n) throws Exception {
        for (Object d : members(o)) if (name(d).equals(n)) return d;
        throw new IllegalArgumentException("no member '" + n + "' in " + typeName(o));
    }

    static Object get(Object o, String n) throws Exception {
        o = of(o);
        Object d = member(o, n);
        if (isCommand(d)) throw new IllegalArgumentException(n + " is a command: call it with :" + n + "(args)");
        return Raw.call(null, d, "TUp", List.of(new Ref(o)));
    }

    /** obj.:name(args): run a command, or set a property (one argument). */
    /** Finished writes (oldest first): {"id", "what", "result"|"error"}; read and cleared by the `writes` root. */
    static final List<Map<String, Object>> log = Collections.synchronizedList(new ArrayList<>());
    static int nextId = 0;

    /**
     * Queue a job on Bitwig's event thread inside an undoable transaction (what API setters use). It runs after
     * the current request returns (the event thread waits for this one), so the result lands in `log`.
     */
    static Object write(BitwigMcpExtension ext, String what, java.util.concurrent.Callable<Object> job) throws Exception {
        int id = ++nextId;
        Runnable r = () -> {
            Map<String, Object> e = new LinkedHashMap<>();
            e.put("id", id); e.put("what", what);
            try { Object v = job.call(); e.put("result", brief(v)); }
            catch (Throwable t) {
                Throwable c = t instanceof java.lang.reflect.InvocationTargetException i && i.getCause() != null ? i.getCause() : t;
                e.put("error", c.getClass().getSimpleName() + ": " + c.getMessage());
            }
            synchronized (log) { log.add(e); if (log.size() > 200) log.remove(0); }
        };
        Raw.call(null, ext.roots.get("app"), "exec", List.of(new Ref(r)));
        return Map.of("queued", id);
    }

    static int uiId() { return ++nextId; }

    static void logResult(int id, String what, java.util.concurrent.Callable<Object> job) {
        Map<String, Object> e = new LinkedHashMap<>();
        e.put("id", id); e.put("what", what);
        try { e.put("result", brief(job.call())); }
        catch (Throwable t) {
            Throwable c = t instanceof java.lang.reflect.InvocationTargetException i && i.getCause() != null ? i.getCause() : t;
            e.put("error", c.getClass().getSimpleName() + ": " + c.getMessage());
        }
        synchronized (log) { log.add(e); if (log.size() > 200) log.remove(0); }
    }

    static Object call(BitwigMcpExtension ext, Object o, String n, List<Object> args) throws Exception {
        Object obj = of(o);
        List<Object> resolved = new ArrayList<>();  // {"$":expr} must be evaluated on this thread
        for (Object a : args) resolved.add(resolve(ext, a));
        if (n.matches("(get|is|find|contains|events|time_to|clip_content_time_to)_.*"))  // queries: no transaction
            return callNow(ext, obj, n, resolved);
        return write(ext, typeName(obj) + "." + n + args, () -> callNow(ext, obj, n, resolved));
    }

    /** Members never copied: identity, derived/display, engine and transport state. */
    static boolean skip(String n, boolean root) {
        if (root && (n.equals("time") || n.equals("duration"))) return true;
        return n.equals("managed_object_ID") || n.endsWith("_id") || n.equals("UUID") || n.equals("seed")
                || n.startsWith("displayed_") || n.startsWith("display_") || n.startsWith("engine_") || n.startsWith("playback_")
                || n.startsWith("current_") || n.startsWith("effective_") || n.startsWith("queued_") || n.startsWith("preview_")
                || n.equals("is_playing") || n.equals("is_queued") || n.equals("is_overdubbing") || n.equals("is_being_recorded")
                || n.equals("is_about_to_be_deleted") || n.equals("original_event") || n.endsWith("_lock")
                || n.equals("max_content_time") || n.equals("min_content_time") || n.equals("max_event_length");
    }

    /** Owned by the object at prefix: inside its document path (objects without a path, e.g. points, count as owned). */
    static boolean owned(Object o, String prefix) {
        String p = path(o);
        return !p.startsWith("float_core.float_document") || p.startsWith(prefix);
    }

    static String path(Object o) { try { return String.valueOf(Raw.call(null, o, "toString", List.of())); } catch (Exception e) { return ""; } }

    /** Deep-copy settings from src to dst (same model type): scalars set when different; owned child objects and
     *  lists of them recursed (lists paired by key+channel when they have those, else by index if same size). */
    static int copyProps(Object src, Object dst, boolean root, List<String> report, int depth) throws Exception {
        if (depth > 8 || !typeName(src).equals(typeName(dst))) return 0;
        int n = 0;
        String sp = path(src), dp = path(dst);
        for (Object d : members(src)) {
            String name = name(d);
            if (isCommand(d) || skip(name, root)) continue;
            Object a, b;
            try { a = Raw.call(null, d, "TUp", List.of(new Ref(src))); b = Raw.call(null, d, "TUp", List.of(new Ref(dst))); }
            catch (Throwable t) { continue; }
            if (a == null || a instanceof String || a instanceof Number || a instanceof Boolean || a instanceof Enum<?>) {
                if (Objects.equals(a, b)) continue;
                try { Raw.call(null, d, "TUp", List.of(new Ref(dst), new Ref(a))); n++; }
                catch (Throwable t) { if (report.size() < 30) report.add(name + ": " + rootCause(t)); }
            } else if (isModel(a) && isModel(b)) {
                if (owned(a, sp) && owned(b, dp)) n += copyProps(a, b, false, report, depth + 1);
            } else if (isModel(a) && b == null && owned(a, sp)) {
                Object made = null;
                try {  // note expression curves: created on demand by their owner
                    if (name.endsWith("_expression_timeline")) {
                        Object kind = callNow(null, a, "get_expression_kind", List.of());
                        made = callNow(null, dst, "get_expression_timeline", List.of(new Ref(kind), true));
                    }
                } catch (Throwable t) { made = null; }
                if (isModel(made)) n += 1 + copyProps(a, made, false, report, depth + 1);
                else if (report.size() < 30) report.add(name + ": source has " + typeName(a) + ", copy has none");
            } else if (a instanceof List<?> la && b instanceof List<?> lb && !la.isEmpty() && isModel(la.get(0))
                       && !hasKey(la.get(0)) && la.size() != lb.size() && owned(la.get(0), sp)) {
                // timeline events missing in the copy (e.g. expression points): insert at the same times, then copy
                try {
                    for (Object x : la) {
                        double t = ((Number) get(x, "time")).doubleValue();
                        boolean exists = false;
                        for (Object y : lb) if (Math.abs(((Number) get(y, "time")).doubleValue() - t) < 1e-9) exists = true;
                        if (!exists) { callNow(null, dst, "insert_event_at_time", Arrays.asList(t, null)); n++; }
                    }
                    List<?> lb2 = (List<?>) Raw.call(null, d, "TUp", List.of(new Ref(dst)));
                    if (lb2.size() == la.size()) for (int i = 0; i < la.size(); i++) n += copyProps(la.get(i), lb2.get(i), false, report, depth + 1);
                    else if (report.size() < 30) report.add(name + ": " + la.size() + " items in source, " + lb2.size() + " in copy");
                } catch (Throwable t) { if (report.size() < 30) report.add(name + ": " + rootCause(t)); }
            } else if (a instanceof List<?> la && b instanceof List<?> lb && !la.isEmpty() && isModel(la.get(0))) {
                Map<String, Object> byKey = new HashMap<>();
                boolean keyed = hasKey(la.get(0));
                if (keyed) for (Object x : lb) byKey.put(key(x), x);
                for (int i = 0; i < la.size(); i++) {
                    Object x = la.get(i), y = keyed ? byKey.get(key(x)) : (la.size() == lb.size() ? lb.get(i) : null);
                    if (y != null && owned(x, sp) && owned(y, dp)) n += copyProps(x, y, false, report, depth + 1);
                }
            }
        }
        return n;
    }

    static boolean hasKey(Object o) { try { member(o, "key"); member(o, "channel"); return true; } catch (Exception e) { return false; } }
    static String key(Object o) { try { return get(o, "key") + "/" + get(o, "channel"); } catch (Exception e) { return "?"; } }
    static String rootCause(Throwable t) {
        while (t.getCause() != null && t.getCause() != t) t = t.getCause();
        return t.getClass().getSimpleName() + ": " + t.getMessage();
    }

    static Object copy(BitwigMcpExtension ext, Object src, Object dst) throws Exception {
        Object s = of(src), d = of(dst);
        return write(ext, "copy_props " + typeName(s), () -> {
            List<String> report = new ArrayList<>();
            int n = copyProps(s, d, true, report, 0);
            Map<String, Object> r = new LinkedHashMap<>();
            r.put("copied", n); if (!report.isEmpty()) r.put("skipped", report);
            return r;
        });
    }

    static List<Map<String, Object>> drain() {
        synchronized (log) { List<Map<String, Object>> r = new ArrayList<>(log); log.clear(); return r; }
    }

    @SuppressWarnings("unchecked")
    static Object callNow(BitwigMcpExtension ext, Object o, String n, List<Object> args) throws Exception {
        Object d = member(o, n);
        if (!isCommand(d)) {
            if (args.size() != 1) throw new IllegalArgumentException(n + " is a property: set it with one value");
            Object cur = Raw.call(null, d, "TUp", List.of(new Ref(o)));
            Object v = arg(ext, args.get(0), cur == null ? null : cur.getClass().getName());
            Raw.call(null, d, "TUp", List.of(new Ref(o), new Ref(v)));
            return Raw.call(null, d, "TUp", List.of(new Ref(o)));
        }
        List<Object> params = (List<Object>) Raw.call(null, d, "EwU", List.of());
        if (params.size() != args.size()) {
            List<String> sig = new ArrayList<>();
            for (Object p : params) sig.add(Raw.call(null, p, "VKP", List.of()) + ": " + Raw.field(p, "YLV"));
            throw new IllegalArgumentException(n + " takes " + sig);
        }
        List<Object> conv = new ArrayList<>();
        for (int i = 0; i < args.size(); i++) {
            Object type = Raw.field(params.get(i), "YLV");
            Object e = args.get(i) instanceof String str ? enumValue(type, str) : null;
            conv.add(e != null ? e : arg(ext, args.get(i), String.valueOf(type)));
        }
        Object r = Raw.call(null, d, "v33", List.of(new Ref(o), new Ref(conv)));
        return isModel(r) ? r : r == null ? "ok" : r;
    }

    /** Signature of every command: name -> [param: type]. */
    static Map<String, Object> commands(Object o) throws Exception {
        o = of(o);
        Map<String, Object> r = new LinkedHashMap<>();
        for (Object d : members(o)) if (isCommand(d)) {
            List<String> sig = new ArrayList<>();
            for (Object p : (List<?>) Raw.call(null, d, "EwU", List.of())) sig.add(Raw.call(null, p, "VKP", List.of()) + ": " + Raw.field(p, "YLV"));
            r.put(name(d), sig);
        }
        return r;
    }

    static Object arg(BitwigMcpExtension ext, Object v, String type) throws Exception {
        if (v instanceof Ref r) return r.value();
        if (type == null) return v;
        String t = type.toLowerCase();
        if (v instanceof List<?> l && t.endsWith("[]")) {
            String et = t.substring(0, t.length() - 2);
            if (et.contains("double")) return l.stream().mapToDouble(x -> ((Number) x).doubleValue()).toArray();
            if (et.contains("int")) return l.stream().mapToInt(x -> ((Number) x).intValue()).toArray();
            if (et.contains("float")) { float[] a = new float[l.size()]; for (int i = 0; i < a.length; i++) a[i] = ((Number) l.get(i)).floatValue(); return a; }
            if (et.contains("bool")) { boolean[] a = new boolean[l.size()]; for (int i = 0; i < a.length; i++) a[i] = (Boolean) l.get(i); return a; }
            if (et.contains("string")) return l.toArray(new String[0]);
        }
        if (v instanceof Number num) {
            if (t.contains("double")) return num.doubleValue();
            if (t.contains("float")) return num.floatValue();
            if (t.contains("long")) return num.longValue();
            if (t.contains("int")) return num.intValue();
            if (t.contains("short")) return num.shortValue();
            if (t.contains("byte")) return num.byteValue();
        }
        if (v instanceof String s && t.contains("uuid")) return UUID.fromString(s);
        if (v instanceof String s) {  // enum by name
            try { Class<?> c = Class.forName(type); if (c.isEnum()) for (Object e : c.getEnumConstants()) if (e.toString().equalsIgnoreCase(s)) return e; }
            catch (ClassNotFoundException ignored) {}
        }
        return v;
    }

    /** {"$":expr} -> Ref(model object); lists resolved element-wise (must run on the request thread). */
    static Object resolve(BitwigMcpExtension ext, Object a) throws Exception {
        if (a instanceof Map<?, ?> m && m.containsKey("$")) return new Ref(of2(ext.eval((String) m.get("$"))));
        if (a instanceof List<?> l && l.stream().anyMatch(x -> x instanceof Map<?, ?> mm && mm.containsKey("$"))) {
            List<Object> out = new ArrayList<>();
            for (Object x : l) { Object r = resolve(ext, x); out.add(r instanceof Ref rr ? rr.value() : r); }
            return new Ref(out);
        }
        return a;
    }

    /** A model enum constant by name (e.g. "PRE_FX", "INT24"), or null if type is not a model enum. */
    static Object enumValue(Object type, String name) {
        try {
            Object def = Raw.field(type, "v33");
            int n = java.lang.reflect.Array.getLength(Raw.call(null, def, "TUp", List.of()));
            List<String> names = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                Object v = Raw.call(null, def, "v33", List.of(i));
                if (String.valueOf(v).equalsIgnoreCase(name)) return v;
                names.add(String.valueOf(v));
            }
            throw new IllegalArgumentException("'" + name + "' is not one of " + names);
        } catch (IllegalArgumentException e) {
            if (e.getMessage() != null && e.getMessage().contains("is not one of")) throw e;
            return null;
        } catch (Exception e) { return null; }
    }

    static Object of2(Object o) { try { return of(o); } catch (Exception e) { return o; } }

    /** All members: name -> value (values), "<type>" (objects), "command" (commands). */
    static Map<String, Object> dump(Object o) throws Exception {
        o = of(o);
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("#type", typeName(o));
        for (Object d : members(o)) {
            String n = name(d);
            if (isCommand(d)) { r.put(n, "command"); continue; }
            try { r.put(n, brief(Raw.call(null, d, "TUp", List.of(new Ref(o))))); }
            catch (Throwable t) { r.put(n, "<" + kind(d) + ">"); }
        }
        return r;
    }

    static Object brief(Object v) throws Exception {
        if (v == null || v instanceof String || v instanceof Number || v instanceof Boolean) return v;
        if (v instanceof Enum<?> || v instanceof UUID) return v.toString();
        if (v instanceof Map<?, ?>) return v;
        if (isModel(v)) return "<" + typeName(v) + ">";
        if (v instanceof Collection<?> c) { List<Object> l = new ArrayList<>(); for (Object x : c) l.add(brief(x)); return l; }
        return String.valueOf(v);
    }

    /** Marks an argument that must be passed as-is (Raw.call converts JSON args). */
    record Ref(Object value) {}
}
