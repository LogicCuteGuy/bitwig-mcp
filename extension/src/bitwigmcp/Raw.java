package bitwigmcp;

import java.lang.reflect.*;
import java.util.*;
import java.lang.invoke.MethodType;

/** Unrestricted reflection on Bitwig's own objects (private fields/methods, statics via a Class target). */
final class Raw {
    static Class<?> cls(Object o) { return o instanceof Class<?> c ? c : o.getClass(); }
    static Object self(Object o, Member m) { return Modifier.isStatic(m.getModifiers()) ? null : o; }

    static List<Class<?>> chain(Class<?> c) {
        List<Class<?>> l = new ArrayList<>();
        for (Class<?> k = c; k != null; k = k.getSuperclass()) l.add(k);
        return l;
    }

    static Object field(Object o, String name) throws Exception {
        for (Class<?> k : chain(cls(o)))
            for (Field f : k.getDeclaredFields())
                if (f.getName().equals(name)) { f.setAccessible(true); return f.get(self(o, f)); }
        throw new IllegalArgumentException("no field " + name + " on " + cls(o).getName());
    }

    static Object call(BitwigMcpExtension ext, Object o, String name, List<Object> args) throws Exception {
        List<Method> cands = new ArrayList<>();
        for (Class<?> k : chain(cls(o)))
            for (Method m : k.getDeclaredMethods())
                if (m.getName().equals(name) && m.getParameterCount() == args.size()) cands.add(m);
        Set<Class<?>> seen = new HashSet<>();
        Deque<Class<?>> q = new ArrayDeque<>(chain(cls(o)));
        while (!q.isEmpty()) for (Class<?> i : q.poll().getInterfaces()) if (seen.add(i)) {
            q.add(i);
            for (Method m : i.getDeclaredMethods())
                if (m.getName().equals(name) && m.getParameterCount() == args.size() && !cands.contains(m)) cands.add(m);
        }
        cands.sort(Comparator.comparingInt(m -> BitwigMcpExtension.score(m, args)));
        Exception last = null;
        for (Method m : cands) {
            Object[] conv = new Object[args.size()];
            try {
                for (int k = 0; k < conv.length; k++) {
                    Object a = args.get(k); Class<?> t = m.getParameterTypes()[k];
                    if (a instanceof Model.Ref r) a = r.value();
                    else if (ext != null) { conv[k] = ext.convert(a, t); continue; }
                    if (a != null && !t.isPrimitive() && !t.isInstance(a)) throw new IllegalArgumentException(a.getClass().getName() + " is not " + t.getName());
                    if (a == null && t.isPrimitive()) throw new IllegalArgumentException("null for " + t);
                    if (a != null && t.isPrimitive() && !MethodType.methodType(t).wrap().returnType().isInstance(a))
                        throw new IllegalArgumentException(a.getClass().getName() + " is not " + t);
                    conv[k] = a;
                }
            }
            catch (Exception e) { last = e; continue; }
            m.setAccessible(true);
            Object r = m.invoke(self(o, m), conv);
            return m.getReturnType() == void.class ? "ok" : r;
        }
        throw new IllegalArgumentException("no method " + name + "/" + args.size() + " on " + cls(o).getName()
                + (last != null ? " (" + last.getMessage() + ")" : ""));
    }

    static String brief(Object v) {
        if (v == null) return "null";
        String s;
        try { s = v.getClass().isArray() ? v.getClass().getComponentType().getName() + "[" + Array.getLength(v) + "]" : String.valueOf(v); }
        catch (Throwable t) { s = "?"; }
        if (s.length() > 120) s = s.substring(0, 120) + "…";
        return v.getClass().getName() + " = " + s;
    }

    static Map<String, Object> fields(Object o) {
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("#class", chain(cls(o)).stream().map(Class::getName).toList());
        for (Class<?> k : chain(cls(o)))
            for (Field f : k.getDeclaredFields()) {
                if (o instanceof Class<?> != Modifier.isStatic(f.getModifiers())) continue;
                try { f.setAccessible(true); r.putIfAbsent(f.getName(), brief(f.get(self(o, f)))); }
                catch (Throwable t) { r.putIfAbsent(f.getName(), f.getType().getName() + " <" + t.getClass().getSimpleName() + ">"); }
            }
        return r;
    }

    static List<String> methods(Object o) {
        List<String> r = new ArrayList<>();
        for (Class<?> k : chain(cls(o)))
            for (Method m : k.getDeclaredMethods()) {
                StringBuilder b = new StringBuilder(k.getSimpleName()).append('.').append(m.getName()).append('(');
                Class<?>[] p = m.getParameterTypes();
                for (int i = 0; i < p.length; i++) b.append(i > 0 ? ", " : "").append(p[i].getName());
                r.add(b.append(") -> ").append(m.getReturnType().getName()).append(Modifier.isStatic(m.getModifiers()) ? " static" : "").toString());
            }
        return r;
    }
}
