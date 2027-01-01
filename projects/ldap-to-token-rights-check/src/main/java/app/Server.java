package app;

import java.nio.file.Path;

public final class Server implements AutoCloseable {
    public static Server start(int port, Path home, Path jars, String gateway) {
        return new Server();
    }

    public int port() {
        return 1;
    }

    @Override
    public void close() {
    }

    public static void main(String[] args) {
    }
}
