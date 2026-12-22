package dev.catbind;

import io.temporal.activity.ActivityOptions;
import io.temporal.common.RetryOptions;
import io.temporal.failure.ActivityFailure;
import io.temporal.failure.ApplicationFailure;
import io.temporal.workflow.Saga;
import io.temporal.workflow.Workflow;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

public class BindWorkflowImpl implements BindWorkflow {
    private final BindActivities act = Workflow.newActivityStub(BindActivities.class, ActivityOptions.newBuilder()
            .setStartToCloseTimeout(Duration.ofSeconds(10))
            .setRetryOptions(RetryOptions.newBuilder()
                    .setInitialInterval(Duration.ofMillis(200))
                    .setBackoffCoefficient(2)
                    .setMaximumAttempts(5)
                    .build())
            .build());
    private final List<Model.Step> steps = new ArrayList<>();
    private String state = "RUNNING";
    private String policy;
    private String reason;

    @Override
    public Model.BindStatus bind(Model.BindInput in) {
        Saga saga = new Saga(new Saga.Options.Builder().build());
        try {
            step("check moratorium", () -> { act.checkMoratorium(in); return "county is open for binding"; });
            saga.addCompensation(() -> compensate("release capacity", () -> act.releaseCapacity(in.key())));
            step("reserve cat capacity", () -> { act.reserveCapacity(in); return "$" + in.quote().dwellingLimit() + " held in " + in.quote().county(); });
            saga.addCompensation(() -> compensate("refund premium", () -> act.refundPayment(in.key())));
            step("take payment", () -> "$" + act.takePayment(in) + " charged under key " + in.key());
            // A storm can be named while payment is in flight, so the gate is checked again before issue.
            step("re-check moratorium", () -> { act.checkMoratorium(in); return "still open"; });
            step("issue policy", () -> { policy = act.issuePolicy(in); return policy; });
            state = "BOUND";
        } catch (ActivityFailure e) {
            reason = e.getCause() instanceof ApplicationFailure f ? f.getOriginalMessage() : e.getMessage();
            saga.compensate();
            state = "DECLINED";
        }
        return status();
    }

    @Override
    public Model.BindStatus status() {
        return new Model.BindStatus(state, policy, reason, List.copyOf(steps));
    }

    private void step(String name, Supplier<String> body) {
        try {
            record(name, "ok", body.get());
        } catch (ActivityFailure e) {
            record(name, "failed", e.getCause() instanceof ApplicationFailure f ? f.getOriginalMessage() : e.getMessage());
            throw e;
        }
    }

    private void compensate(String name, Runnable body) {
        body.run();
        record(name, "compensated", "undone");
    }

    private void record(String name, String outcome, String detail) {
        steps.add(new Model.Step(Instant.ofEpochMilli(Workflow.currentTimeMillis()).toString(), name, outcome, detail));
    }
}
