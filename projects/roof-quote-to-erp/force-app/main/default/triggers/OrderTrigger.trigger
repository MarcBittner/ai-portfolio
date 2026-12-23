trigger OrderTrigger on Order (after update) {
    OrderSubmitHandler.afterUpdate(Trigger.new, Trigger.oldMap);
}
