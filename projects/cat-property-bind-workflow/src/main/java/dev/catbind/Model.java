package dev.catbind;

import java.util.List;

public final class Model {
    private Model() {}

    public enum Fault { NONE, PAYMENT_TIMEOUT_AFTER_CHARGE, POLICY_SYSTEM_OUTAGE, POLICY_SYSTEM_REJECTS, STORM_NAMED_MID_BIND }

    public record QuoteRequest(String county, long dwellingLimit, int yearBuilt, int milesToCoast, String roof) {}

    public record Quote(String id, String county, long dwellingLimit, int premium, int hurricaneDeductible, List<String> rating) {}

    public record BindRequest(String quoteId, String fault) {}

    public record BindInput(String key, Quote quote, Fault fault) {}

    public record Step(String at, String name, String outcome, String detail) {}

    public record BindStatus(String state, String policyNumber, String reason, List<Step> steps) {}
}
