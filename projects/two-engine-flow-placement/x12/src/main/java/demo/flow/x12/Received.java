package demo.flow.x12;

import java.util.Map;

/**
 * A readable interchange and what is wrong inside it. {@code setErrors} maps a set control number to
 * its AK5 code; {@code groupError} is the AK9 code, or empty.
 */
public record Received(Interchange interchange, Map<String, String> setErrors, String groupError,
        int declaredSets, String detail) {

    public boolean clean() {
        return setErrors.isEmpty() && groupError.isEmpty();
    }
}
