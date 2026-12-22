package dev.evsdk;

/** Android and JVM interface over the C API. Events arrive on the thread that calls feed. */
public final class Session implements AutoCloseable {
    public interface Listener {
        void onEvent(int type, long timeMs, float levelDb);
    }

    public static final class EvsdkException extends RuntimeException {
        private static final long serialVersionUID = 1L;

        public final int status;

        EvsdkException(int status, String name) {
            super(name);
            this.status = status;
        }
    }

    static {
        System.loadLibrary("evsdk_jni");
    }

    private long handle;

    public Session(int sampleRateHz, int hangoverMs, float thresholdDb) {
        handle = nativeCreate(sampleRateHz, hangoverMs, thresholdDb);
    }

    public void start(Listener listener) {
        nativeStart(open(), listener);
    }

    public void feed(short[] pcm) {
        nativeFeed(open(), pcm);
    }

    public void stop() {
        nativeStop(open());
    }

    @Override
    public void close() {
        if (handle != 0) {
            nativeDestroy(handle);
            handle = 0;
        }
    }

    private long open() {
        if (handle == 0) {
            throw new IllegalStateException("session is closed");
        }
        return handle;
    }

    private static native long nativeCreate(int sampleRateHz, int hangoverMs, float thresholdDb);

    private static native void nativeStart(long handle, Listener listener);

    private static native void nativeFeed(long handle, short[] pcm);

    private static native void nativeStop(long handle);

    private static native void nativeDestroy(long handle);
}
