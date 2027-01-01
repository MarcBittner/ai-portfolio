package demo.flow.app;

import demo.flow.app.Facts.Answer;
import demo.flow.app.Facts.Change;
import demo.flow.app.Facts.Protocol;
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;

/** Where a flow belongs. The whole policy is the table below; one test per row. */
public final class Rules {

    public enum Kind {
        MOVE, STAY, PERSON
    }

    public record Rule(String id, String sentence, Kind vote, Function<Facts, String> read,
            Predicate<Facts> applies) {
    }

    public record Verdict(Kind kind, String sentence, List<Rule> rules) {

        public List<String> ids() {
            return rules.stream().map(Rule::id).toList();
        }
    }

    private static final long LARGE = 10 * Facts.MB;

    private static final Function<Facts, String> ANSWER = f -> "answer needed " + f.answer().label;
    private static final Function<Facts, String> PARTNER = f -> "partner connects by " + f.protocol().label;

    public static final List<Rule> TABLE = List.of(
            new Rule("A", "A caller stays on the line until the answer comes.", Kind.MOVE, ANSWER,
                    f -> f.answer() == Answer.NOW),
            new Rule("B", "The partner already calls an API: one program asking another directly.", Kind.MOVE,
                    PARTNER, f -> f.protocol() == Protocol.API),
            new Rule("C", "The answer is due within minutes.", Kind.MOVE, ANSWER,
                    f -> f.answer() == Answer.MINUTES),
            new Rule("D", "It changes every month or more often, and someone needs it the same day.", Kind.MOVE,
                    f -> "changes " + f.change().label + ", answer needed " + f.answer().label,
                    f -> f.change() == Change.MONTHLY && f.answer() != Answer.NEXT_DAY),
            new Rule("E", "A file of 10 MB or more should travel unopened, as a stream.", Kind.STAY,
                    f -> "size " + f.size(), f -> f.bytes() >= LARGE),
            new Rule("F", "The partner drops files in a folder. Those wait for the file transfer move.", Kind.STAY,
                    PARTNER, f -> f.protocol() == Protocol.SFTP),
            new Rule("G", "A standard partner document that rarely changes gains nothing by moving.", Kind.STAY,
                    f -> "format " + f.format().label.split(":")[0] + ", changes " + f.change().label,
                    f -> f.format().x12 && f.change() != Change.MONTHLY),
            new Rule("H", "Nobody needs it before the next day.", Kind.STAY, ANSWER,
                    f -> f.answer() == Answer.NEXT_DAY));

    private Rules() {
    }

    public static Verdict decide(Facts facts) {
        List<Rule> matched = TABLE.stream().filter(rule -> rule.applies().test(facts)).toList();
        Rule move = matched.stream().filter(rule -> rule.vote() == Kind.MOVE).findFirst().orElse(null);
        Rule stay = matched.stream().filter(rule -> rule.vote() == Kind.STAY).findFirst().orElse(null);
        if (move != null && stay != null) {
            return new Verdict(Kind.PERSON, "A person decides: rules " + move.id() + " and " + stay.id()
                    + " disagree", matched);
        }
        return move != null ? new Verdict(Kind.MOVE, "Move it to the newer platform", matched)
                : new Verdict(Kind.STAY, "Leave it where it is", matched);
    }
}
