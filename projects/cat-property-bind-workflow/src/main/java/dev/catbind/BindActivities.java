package dev.catbind;

import io.temporal.activity.ActivityInterface;

@ActivityInterface
public interface BindActivities {
    void checkMoratorium(Model.BindInput in);
    void reserveCapacity(Model.BindInput in);
    void releaseCapacity(String key);
    int takePayment(Model.BindInput in);
    void refundPayment(String key);
    String issuePolicy(Model.BindInput in);
}
