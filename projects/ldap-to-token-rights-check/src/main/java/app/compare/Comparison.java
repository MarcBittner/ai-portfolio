package app.compare;

import java.nio.file.Path;
import java.util.List;

public final class Comparison implements AutoCloseable {
    public record Answer(String status, String body) {
    }

    public record Cell(String person, String action, String amount, String request, Answer before, Answer after,
            String verdict, String decidedAt) {
    }

    public record TokenCheck(String name, Answer before, Answer after) {
    }

    public record Result(List<Cell> cells, List<TokenCheck> tokenChecks, List<Cell> differences, boolean passed) {
    }

    public Comparison(Path home, Path jars) {
    }

    public Result run(String mapping, boolean askIssuer) {
        return new Result(List.of(), List.of(), List.of(), false);
    }

    @Override
    public void close() {
    }
}
