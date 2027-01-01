package demo.flow.engine;

import java.io.InputStream;
import java.io.OutputStream;
import java.util.function.Supplier;

/**
 * One message for an engine. A file flow also has its content as a stream and a place to pass it to;
 * both are null otherwise.
 */
public record Job(String flow, String document, boolean keepUnitHabit, Supplier<InputStream> file,
        OutputStream fileTarget) {

    public static Job of(String flow, String document, boolean keepUnitHabit) {
        return new Job(flow, document, keepUnitHabit, null, null);
    }
}
