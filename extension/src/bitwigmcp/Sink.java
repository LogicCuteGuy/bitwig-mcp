package bitwigmcp;

import java.io.*;
import java.lang.reflect.*;
import java.util.*;

/**
 * Receiver for Bitwig's own render flow (the one its command server uses):
 * audio bytes (jSK.v33(byte[])) go to a file; progress (XWT), completion and errors (Tl3) are recorded.
 * Obfuscated interface names are from Bitwig 6.1.
 */
final class Sink {
    final Map<String, Object> state = Collections.synchronizedMap(new LinkedHashMap<>());
    final Object proxy;
    private OutputStream out;
    private final String path;

    Sink(ClassLoader cl, String path) throws Exception {
        this.path = path;  // file is opened on the first audio chunk, so unused sinks never lock it
        state.put("path", path); state.put("bytes", 0L); state.put("chunks", 0); state.put("progress", 0.0);
        state.put("done", false); state.put("error", null);
        Class<?>[] ifs = {Class.forName("com.bitwig.flt.document.core.iface.jSK", true, cl),
                Class.forName("com.bitwig.flt.document.core.iface.XWT", true, cl),
                Class.forName("com.bitwig.base.async.Tl3", true, cl)};
        proxy = Proxy.newProxyInstance(cl, ifs, (p, m, a) -> {
            String n = m.getName();
            Object x = a == null || a.length == 0 ? null : a[0];
            synchronized (state) {
                if (n.equals("v33") && x instanceof byte[] b) {
                    if (out == null) out = path == null || path.isEmpty() ? OutputStream.nullOutputStream() : new BufferedOutputStream(new FileOutputStream(path));
                    out.write(b);
                    state.put("bytes", (Long) state.get("bytes") + b.length);
                    state.put("chunks", (Integer) state.get("chunks") + 1);
                } else if (n.equals("v33") && x instanceof Double d) state.put("progress", d);
                else if (n.equals("v33") && (x instanceof String || x instanceof Throwable)) {
                    state.put("error", String.valueOf(x)); finish();
                } else if (n.equals("taskCompleted") || (n.equals("v33") && a == null)) {
                    state.put(n.equals("taskCompleted") ? "completed" : "data_end", true);
                    if (n.equals("v33")) finish();
                } else if (n.equals("hashCode")) return System.identityHashCode(p);
                else if (n.equals("equals")) return p == x;
                else if (n.equals("toString")) return "Sink" + state;
                else state.put("call_" + n, String.valueOf(x));
            }
            return null;
        });
    }

    /** usM.v33(from, to, jSK): queue a render of this audio source (beats) into this sink. */
    Object request(Object source, double from, double to) throws Exception {
        Class<?> jsk = proxy.getClass().getInterfaces()[0];
        Method m = source.getClass().getMethod("v33", double.class, double.class, jsk);
        m.setAccessible(true); m.invoke(source, from, to, proxy);
        return "queued";
    }

    /** jTJ.v33(XWT, Tl3): start rendering everything queued on the project. */
    Object start(Object doc) throws Exception {
        Class<?>[] i = proxy.getClass().getInterfaces();
        Method m = doc.getClass().getMethod("v33", i[1], i[2]);
        m.setAccessible(true); m.invoke(doc, proxy, proxy);
        return "started";
    }

    private void finish() {
        try { if (out != null) out.close(); } catch (IOException ignored) {}
        state.put("done", true);
    }
}
