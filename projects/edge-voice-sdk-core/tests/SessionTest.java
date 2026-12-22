import dev.evsdk.Session;
import java.util.ArrayList;
import java.util.List;

public final class SessionTest {
    static void check(boolean ok, String what) {
        if (!ok) {
            throw new AssertionError(what);
        }
    }

    public static void main(String[] args) {
        short[] pcm = new short[32000];
        for (int i = 4800; i < 16000; i++) {
            pcm[i] = (short) ((i / 40) % 2 == 1 ? 6000 : -6000);
        }
        List<Integer> types = new ArrayList<>();
        try (Session s = new Session(16000, 300, -35f)) {
            try {
                s.feed(pcm);
                check(false, "feed before start must throw");
            } catch (Session.EvsdkException e) {
                check(e.getMessage().equals("E_BAD_STATE"), e.getMessage());
            }
            s.start((type, timeMs, levelDb) -> types.add(type));
            s.feed(pcm);
            s.stop();
            check(types.equals(List.of(1, 2, 3)), "events " + types);

            s.start((type, timeMs, levelDb) -> {
                throw new UnsupportedOperationException("listener");
            });
            try {
                s.feed(pcm);
                check(false, "listener exception must reach the caller");
            } catch (UnsupportedOperationException expected) {
                // the native loop finished without calling the listener again
            }
        }
        try {
            new Session(11025, 300, -35f).close();
            check(false, "bad sample rate must throw");
        } catch (Session.EvsdkException e) {
            check(e.getMessage().equals("E_INVALID_ARG"), e.getMessage());
        }
        System.out.println("JNI tests passed");
    }
}
