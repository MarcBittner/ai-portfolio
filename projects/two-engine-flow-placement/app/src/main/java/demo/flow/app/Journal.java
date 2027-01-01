package demo.flow.app;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.List;

/** An append-only file of rows, forced to disk before the caller goes on. */
final class Journal {

    private static final String END = "end";

    private final Path file;

    Journal(Path file) {
        this.file = file;
    }

    synchronized void append(String... values) {
        List<String> encoded = new ArrayList<>();
        for (String value : values) {
            encoded.add(Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8)));
        }
        encoded.add(END);
        try (FileChannel channel = FileChannel.open(file, StandardOpenOption.CREATE, StandardOpenOption.WRITE,
                StandardOpenOption.APPEND)) {
            ByteBuffer line = ByteBuffer.wrap((String.join("\t", encoded) + "\n").getBytes(StandardCharsets.US_ASCII));
            while (line.hasRemaining()) {
                channel.write(line);
            }
            channel.force(false);
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }

    /** Every complete row. A row cut short by a stop in mid-write is not one. */
    List<String[]> rows() {
        if (!Files.exists(file)) {
            return List.of();
        }
        try {
            List<String[]> rows = new ArrayList<>();
            for (String line : Files.readAllLines(file, StandardCharsets.US_ASCII)) {
                String[] parts = line.split("\t", -1);
                if (!parts[parts.length - 1].equals(END)) {
                    continue;
                }
                rows.add(Arrays.stream(parts, 0, parts.length - 1)
                        .map(part -> new String(Base64.getDecoder().decode(part), StandardCharsets.UTF_8))
                        .toArray(String[]::new));
            }
            return rows;
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }
}
