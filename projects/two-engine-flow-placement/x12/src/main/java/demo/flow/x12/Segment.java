package demo.flow.x12;

import java.util.List;

public record Segment(String id, List<String> elements) {

    public static Segment of(String id, String... elements) {
        return new Segment(id, List.of(elements));
    }

    /** Elements are numbered from 1, as in the standard; an absent one is empty. */
    public String get(int number) {
        return number <= elements.size() ? elements.get(number - 1) : "";
    }
}
