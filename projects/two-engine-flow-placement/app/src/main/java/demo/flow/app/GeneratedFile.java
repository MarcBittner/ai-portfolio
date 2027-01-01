package demo.flow.app;

import java.io.InputStream;

/** A made-up file of any size, produced as it is read, so that it is never held anywhere whole. */
final class GeneratedFile extends InputStream {

    private long left;
    private long state;

    GeneratedFile(long bytes, long seed) {
        this.left = bytes;
        this.state = seed | 1;
    }

    @Override
    public int read() {
        if (left == 0) {
            return -1;
        }
        left--;
        state ^= state << 13;
        state ^= state >>> 7;
        state ^= state << 17;
        return (int) (state & 0xff);
    }

    @Override
    public int read(byte[] buffer, int offset, int length) {
        if (left == 0) {
            return -1;
        }
        int count = (int) Math.min(length, left);
        for (int i = 0; i < count; i++) {
            buffer[offset + i] = (byte) read();
        }
        return count;
    }
}
