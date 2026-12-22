package dev.catbind;

import io.temporal.api.common.v1.WorkflowExecution;
import io.temporal.api.enums.v1.EventType;
import io.temporal.api.history.v1.HistoryEvent;
import io.temporal.api.enums.v1.WorkflowIdReusePolicy;
import io.temporal.api.workflowservice.v1.GetWorkflowExecutionHistoryRequest;
import io.temporal.client.WorkflowClient;
import io.temporal.client.WorkflowClientOptions;
import io.temporal.client.WorkflowExecutionAlreadyStarted;
import io.temporal.client.WorkflowOptions;
import io.temporal.client.WorkflowStub;
import io.temporal.serviceclient.WorkflowServiceStubs;
import io.temporal.serviceclient.WorkflowServiceStubsOptions;
import io.temporal.testing.TestEnvironmentOptions;
import io.temporal.testing.TestWorkflowEnvironment;
import io.temporal.worker.Worker;
import io.temporal.worker.WorkerFactory;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/** Owns the Temporal client and worker. TEMPORAL_ADDRESS selects a real server; otherwise the SDK's in-memory server. */
public class BindService implements AutoCloseable {
    static final String QUEUE = "bind";
    private final TestWorkflowEnvironment embedded;
    private final WorkflowServiceStubs stubs;
    private final WorkflowClient client;
    private final WorkerFactory factory;
    final String server;

    public BindService(String address, CatBook book, Ledger ledger) {
        Worker worker;
        if (address == null || address.isBlank()) {
            embedded = TestWorkflowEnvironment.newInstance(TestEnvironmentOptions.newBuilder().setUseTimeskipping(false).build());
            client = embedded.getWorkflowClient();
            stubs = null;
            factory = null;
            server = "Temporal in-memory server";
            worker = embedded.newWorker(QUEUE);
        } else {
            embedded = null;
            stubs = WorkflowServiceStubs.newServiceStubs(WorkflowServiceStubsOptions.newBuilder().setTarget(address).build());
            client = WorkflowClient.newInstance(stubs, WorkflowClientOptions.newBuilder().build());
            factory = WorkerFactory.newInstance(client);
            server = "Temporal server";
            worker = factory.newWorker(QUEUE);
        }
        worker.registerWorkflowImplementationTypes(BindWorkflowImpl.class);
        worker.registerActivitiesImplementations(new BindActivitiesImpl(book, ledger));
        if (embedded != null) embedded.start(); else factory.start();
    }

    /** Starts the bind for this key, or returns the result of the one already running or done. */
    public Result bind(Model.BindInput in) {
        String id = "bind-" + in.key();
        BindWorkflow wf = client.newWorkflowStub(BindWorkflow.class, WorkflowOptions.newBuilder()
                .setWorkflowId(id)
                .setTaskQueue(QUEUE)
                .setWorkflowIdReusePolicy(WorkflowIdReusePolicy.WORKFLOW_ID_REUSE_POLICY_REJECT_DUPLICATE)
                .build());
        boolean replayed = false;
        try {
            WorkflowClient.start(wf::bind, in);
        } catch (WorkflowExecutionAlreadyStarted e) {
            replayed = true;
        }
        WorkflowStub stub = client.newUntypedWorkflowStub(id);
        Model.BindStatus status = stub.getResult(Model.BindStatus.class);
        return new Result(id, replayed, status, history(id));
    }

    public record Result(String workflowId, boolean duplicate, Model.BindStatus status, List<String> history) {}

    List<String> history(String workflowId) {
        List<String> out = new ArrayList<>();
        var response = client.getWorkflowServiceStubs().blockingStub().getWorkflowExecutionHistory(
                GetWorkflowExecutionHistoryRequest.newBuilder()
                        .setNamespace(client.getOptions().getNamespace())
                        .setExecution(WorkflowExecution.newBuilder().setWorkflowId(workflowId))
                        .build());
        for (HistoryEvent e : response.getHistory().getEventsList()) {
            EventType t = e.getEventType();
            String name = t.name().replace("EVENT_TYPE_", "");
            if (name.startsWith("WORKFLOW_TASK")) continue;
            if (t == EventType.EVENT_TYPE_ACTIVITY_TASK_SCHEDULED)
                name += " " + e.getActivityTaskScheduledEventAttributes().getActivityType().getName();
            if (t == EventType.EVENT_TYPE_ACTIVITY_TASK_STARTED) {
                var a = e.getActivityTaskStartedEventAttributes();
                name += " attempt " + a.getAttempt() + (a.hasLastFailure() ? " (after: " + a.getLastFailure().getMessage() + ")" : "");
            }
            out.add(e.getEventId() + " " + name);
        }
        return out;
    }

    static String newKey() {
        return UUID.randomUUID().toString().substring(0, 8);
    }

    @Override
    public void close() {
        if (embedded != null) embedded.close();
        else {
            factory.shutdown();
            stubs.shutdown();
        }
    }
}
