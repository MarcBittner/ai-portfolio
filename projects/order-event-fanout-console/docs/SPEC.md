# Spec

Written before the code, for a coding agent to build against. Each rule names the test that proves it; `SpecTest` fails if a named test is missing.

| Id | Rule | Test |
| --- | --- | --- |
| R1 | One published event reaches every subscribed queue. | `PipelineTest#publishFansOutToEveryQueue` |
| R2 | A transient payment error is retried with backoff and charges once. | `PipelineTest#paymentTimeoutRetriesWithBackoff` |
| R3 | A message that fails three times moves to the dead-letter queue. | `PipelineTest#badOrderGoesToDeadLetterAfterThreeReceives` |
| R4 | One failing subscriber does not stop the others. | `PipelineTest#searchOutageDoesNotStopFulfillment` |
| R5 | Redrive after a fix completes the order. | `PipelineTest#redriveAfterFixCompletesTheOrder` |
| R6 | A repeated event changes nothing. | `PipelineTest#duplicateDeliveryIsSkipped` |
| R7 | A rejected shipment refunds the payment and releases the stock. | `PipelineTest#rejectedShipmentIsCompensated` |
| R8 | A model answer without valid citations is not shown. | `AssistantTest#uncitedModelAnswerIsReplaced` |
| R9 | A model answer that contradicts the order's records is not shown. | `AssistantTest#claimThatContradictsTheRecordsIsReplaced` |
