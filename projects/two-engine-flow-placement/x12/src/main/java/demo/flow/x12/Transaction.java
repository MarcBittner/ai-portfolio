package demo.flow.x12;

import java.util.List;

/** One transaction set; {@code body} is what stands between ST and SE. */
public record Transaction(String type, String control, List<Segment> body) {
}
