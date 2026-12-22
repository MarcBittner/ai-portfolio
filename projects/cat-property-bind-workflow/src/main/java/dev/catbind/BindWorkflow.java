package dev.catbind;

import io.temporal.workflow.QueryMethod;
import io.temporal.workflow.WorkflowInterface;
import io.temporal.workflow.WorkflowMethod;

@WorkflowInterface
public interface BindWorkflow {
    @WorkflowMethod
    Model.BindStatus bind(Model.BindInput in);

    @QueryMethod
    Model.BindStatus status();
}
