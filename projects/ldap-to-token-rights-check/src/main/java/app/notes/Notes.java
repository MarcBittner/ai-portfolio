package app.notes;

import app.map.CodeMap;
import java.util.List;

public final class Notes {
    public record Claim(String piece, String text, String file, int line) {
    }

    public record Checked(List<Claim> kept, int dropped) {
    }

    public record Written(String source, List<Claim> notes, int dropped) {
    }

    public Notes(String gateway) {
    }

    public static Checked check(CodeMap map, String upgrade, List<Claim> claims) {
        return new Checked(List.of(), 0);
    }

    public Written write(CodeMap map, String upgrade) {
        return new Written("", List.of(), 0);
    }
}
