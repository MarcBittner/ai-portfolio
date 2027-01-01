package app.map;

import java.util.List;
import java.util.Set;

public record CodeMap(List<String> tables, List<Part> parts, List<Entry> entries, List<Access> access,
        List<Check> checks, List<NotRead> notRead) {

    public record Part(String id, String name, boolean listed, List<String> files) {
    }

    public record Entry(String handler, String kind, String method, String path, String action, boolean amounts,
            String part, String file, int line) {
    }

    public record Access(String entry, String table, boolean write, String file, int line) {
    }

    public record Check(String entry, String call, String file, int line) {
    }

    public record NotRead(String file, int line, String why) {
    }

    public record Mark(String file, int line, String why) {
    }

    public record Reach(Set<String> files, List<Mark> marks) {
    }

    public record Piece(String name, List<String> files, List<String> after, String risk, String why, String check,
            List<Mark> marks) {
    }

    public Part part(String id) {
        return parts.stream().filter(p -> p.id().equals(id)).findFirst().orElse(null);
    }

    public Reach reach(String upgrade) {
        return new Reach(Set.of(), List.of());
    }

    public List<Piece> pieces(String upgrade) {
        return List.of();
    }
}
