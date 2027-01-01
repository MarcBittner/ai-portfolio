package app.map;

import java.nio.file.Path;
import java.util.List;

public final class MapReader {
    public static CodeMap read(Path home) {
        return new CodeMap(List.of(), List.of(), List.of(), List.of(), List.of(), List.of());
    }
}
