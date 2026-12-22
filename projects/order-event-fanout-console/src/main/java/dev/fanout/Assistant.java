package dev.fanout;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Set;
import java.util.function.BiFunction;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;

/** Answers questions about one order from its event log and the runbooks, and checks what the model says. */
@Service
public class Assistant {
    public record Source(int n, String title, String text) {}

    public record Answer(String text, String answeredBy, String check, List<Source> sources) {}

    private static final String SYSTEM = "You are a support engineer's assistant. Answer only from the numbered sources, "
            + "in at most three sentences. Put a citation such as [1] after each claim. Do not invent causes or steps.";
    private static final Pattern CITATION = Pattern.compile("\\[(\\d+)]");
    private static final Pattern ORDER_ID = Pattern.compile("ORD-\\d+");

    private final Retriever retriever = new Retriever();
    private final BiFunction<String, String, Model.Reply> chat;

    @Autowired
    public Assistant(Model model) {
        this(model::chat);
    }

    Assistant(BiFunction<String, String, Model.Reply> chat) {
        this.chat = chat;
    }

    public Answer ask(Pipeline.Order order, String question) {
        List<Source> sources = sources(order, question);
        StringBuilder prompt = new StringBuilder();
        sources.forEach(s -> prompt.append('[').append(s.n()).append("] ").append(s.title()).append('\n')
                .append(s.text()).append("\n\n"));
        prompt.append("Question about ").append(order.id()).append(": ").append(question);
        Model.Reply reply = chat.apply(SYSTEM, prompt.toString());
        String problem = reply == null ? "No model answered" : problem(reply.text(), order.id(), sources.size());
        if (problem.isEmpty()) {
            problem = contradiction(reply.text(), order);
        }
        if (problem.isEmpty()) {
            return new Answer(reply.text(), reply.label(), "Every citation points at a source below", sources);
        }
        return new Answer(fromRecords(order, sources), "Built from the records (no model)", problem, sources);
    }

    static String problem(String text, String orderId, int sourceCount) {
        Matcher cited = CITATION.matcher(text);
        int count = 0;
        while (cited.find()) {
            int n = Integer.parseInt(cited.group(1).length() > 3 ? "0" : cited.group(1));
            if (n < 1 || n > sourceCount) {
                return "Model answer cited a source that does not exist";
            }
            count++;
        }
        if (count == 0) {
            return "Model answer had no citation";
        }
        Matcher other = ORDER_ID.matcher(text);
        while (other.find()) {
            if (!other.group().equals(orderId)) {
                return "Model answer mentioned a different order";
            }
        }
        return "";
    }

    /** A small model can cite real sources and still report an outcome that did not happen. */
    static String contradiction(String text, Pipeline.Order order) {
        String said = text.toLowerCase();
        Set<String> ran = order.steps().stream().filter(s -> !s.status().equals("not-run"))
                .map(StateMachine.Step::state).collect(Collectors.toSet());
        boolean wrong = said.contains("cancel") && !order.outcome().equals("Cancelled")
                || said.contains("refund") && !ran.contains("RefundPayment")
                || said.contains("releas") && !ran.contains("ReleaseStock")
                || !order.stuck() && said.matches("(?s).*(stopped|failed all|all (the )?(attempts|retries) failed|dead.letter).*");
        return wrong ? "Model answer reported something the records do not show" : "";
    }

    private List<Source> sources(Pipeline.Order order, String question) {
        List<String> failures = new ArrayList<>();
        order.deliveries().stream().filter(d -> !d.error().isEmpty()).forEach(d -> failures.add(d.error()));
        order.steps().stream().filter(s -> !s.detail().isEmpty()).forEach(s -> failures.add(s.detail()));
        List<String> log = order.log().stream()
                .filter(l -> l.message().matches("(?is).*(fail|dead-letter|retrying|caught|skip|already|redrive|operator|moved).*")
                        || l.component().equals("operator"))
                .map(l -> "t+" + l.at() + "s " + l.component() + " " + l.message()).toList();
        List<Source> sources = new ArrayList<>();
        sources.add(new Source(1, order.id() + " current state", state(order)));
        sources.add(new Source(2, order.id() + " event log",
                log.isEmpty() ? "No failures, retries or skipped messages." : String.join("\n",
                        log.subList(Math.max(0, log.size() - 8), log.size()))));
        String errors = String.join(" ", failures);
        List<Retriever.Doc> found = new ArrayList<>(retriever.search(errors + " " + question + (order.stuck() ? " dead letter redrive" : ""), 8));
        found.sort(Comparator.comparing((Retriever.Doc d) -> !errors.contains(d.title().split(":")[0]))
                .thenComparing(d -> !(order.stuck() && d.id().equals("dead-letter"))));
        for (Retriever.Doc doc : found.subList(0, Math.min(2, found.size()))) {
            sources.add(new Source(sources.size() + 1, "Runbook: " + doc.title(), doc.text()));
        }
        return sources;
    }

    private static String state(Pipeline.Order order) {
        StringBuilder out = new StringBuilder("Workflow result: " + order.outcome() + ".");
        order.deliveries().forEach(d -> out.append(' ').append(d.queue()).append(": ").append(d.status())
                .append(" after ").append(d.receives()).append(d.receives() == 1 ? " receive" : " receives")
                .append(d.error().isEmpty() ? "." : " (" + d.error() + ")."));
        return out.toString();
    }

    private static String fromRecords(Pipeline.Order order, List<Source> sources) {
        String text = state(order) + " [1]";
        for (Source s : sources) {
            int at = s.text().indexOf("What to do: ");
            if (s.title().startsWith("Runbook") && at >= 0) {
                return text + " " + s.title() + " says: " + s.text().substring(at + 12).strip() + " [" + s.n() + "]";
            }
        }
        return text;
    }
}
