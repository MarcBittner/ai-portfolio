package dev.catbind;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

class BindWorkflowTest {
    private final CatBook book = new CatBook();
    private final Ledger ledger = new Ledger();
    private final BindService binds = new BindService(null, book, ledger);

    @AfterEach
    void close() { binds.close(); }

    private Model.Quote quote(String county) {
        return Rating.quote("Q-1", new Model.QuoteRequest(county, 500_000, 2010, 3, "hip"));
    }

    private BindService.Result bind(String key, String county, Model.Fault fault) {
        return binds.bind(new Model.BindInput(key, quote(county), fault));
    }

    private void assertMoney(String key, int refunded, int policies) {
        Map<String, Object> t = ledger.totals(key);
        assertEquals(quote("Charleston").premium(), t.get("charged"));
        assertEquals(refunded, t.get("refunded"));
        assertEquals(policies, t.get("policies"));
    }

    @Test
    void timeoutAfterChargeIsRetriedAndChargesOnce() {
        var r = bind("key-timeout", "Charleston", Model.Fault.PAYMENT_TIMEOUT_AFTER_CHARGE);
        assertEquals("BOUND", r.status().state());
        assertTrue(r.history().stream().anyMatch(h -> h.contains("attempt 2")));
        assertMoney("key-timeout", 0, 1);
    }

    @Test
    void duplicateKeyReturnsTheFirstBind() {
        var first = bind("key-dup", "Charleston", Model.Fault.NONE);
        var second = bind("key-dup", "Charleston", Model.Fault.NONE);
        assertTrue(second.duplicate());
        assertEquals(first.status().policyNumber(), second.status().policyNumber());
    }

    @Test
    void stormNamedMidBindRefundsAndReleasesCapacity() {
        var r = bind("key-storm", "Charleston", Model.Fault.STORM_NAMED_MID_BIND);
        assertEquals("DECLINED", r.status().state());
        assertMoney("key-storm", quote("Charleston").premium(), 0);
        assertEquals(0L, reserved("Charleston"));
    }

    @Test
    void policyRejectionCompensates() {
        var r = bind("key-reject", "Charleston", Model.Fault.POLICY_SYSTEM_REJECTS);
        assertEquals("DECLINED", r.status().state());
        assertMoney("key-reject", quote("Charleston").premium(), 0);
        assertEquals(0L, reserved("Charleston"));
    }

    @Test
    void capacityLimitDeclinesBeforeAnyCharge() {
        for (int i = 0; i < 4; i++) assertEquals("BOUND", bind("key-g" + i, "Galveston", Model.Fault.NONE).status().state());
        var r = bind("key-g4", "Galveston", Model.Fault.NONE);
        assertEquals("DECLINED", r.status().state());
        assertEquals(0, ledger.totals("key-g4").get("charged"));
        assertEquals(2_000_000L, reserved("Galveston"));
    }

    private long reserved(String county) {
        return (Long) ((Map<?, ?>) book.exposure().get(county)).get("reserved");
    }
}
