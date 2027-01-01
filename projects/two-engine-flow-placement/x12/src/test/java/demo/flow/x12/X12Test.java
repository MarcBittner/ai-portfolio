package demo.flow.x12;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

class X12Test {

    private static String order() {
        return X12.write(new Interchange("RETAILN", "MAKER", "270104", "0800", "000000101", "PO", "101",
                List.of(new Transaction("850", "0001", List.of(
                        Segment.of("BEG", "00", "SA", "PO-7001", "", "20270104"),
                        Segment.of("PO1", "1", "5", "EA", "48.50", "", "VP", "PMP-100"))))));
    }

    @Test
    void readsWhatItWrites() {
        Received received = X12.read(order());
        assertTrue(received.clean());
        assertEquals("RETAILN", received.interchange().sender());
        assertEquals("000000101", received.interchange().control());
        assertEquals("PO-7001", received.interchange().sets().get(0).body().get(0).get(3));
        assertTrue(order().contains("SE*4*0001~"), "ST and SE are counted too");
    }

    @Test
    void aWrongSegmentCountIsRejectedWithCode4InThe997() {
        Received received = X12.read(order().replace("SE*4*", "SE*3*"));
        assertEquals("4", received.setErrors().get("0001"));
        String ack = X12.functionalAck(received, "000000001", "270104", "0801");
        assertTrue(ack.contains("AK1*PO*101~"), ack);
        assertTrue(ack.contains("AK5*R*4~"), ack);
        assertTrue(ack.contains("AK9*R*1*1*0~"), ack);
    }

    @Test
    void aGoodGroupIsAccepted() {
        String ack = X12.functionalAck(X12.read(order()), "000000001", "270104", "0801");
        assertTrue(ack.contains("AK5*A~"), ack);
        assertTrue(ack.contains("AK9*A*1*1*1~"), ack);
        assertTrue(X12.read(ack).clean(), "the 997 is itself well formed");
    }

    @Test
    void aWrongSetCountInTheGroupIsRejectedWithCode5() {
        Received received = X12.read(order().replace("GE*1*", "GE*2*"));
        assertEquals("5", received.groupError());
        String ack = X12.functionalAck(received, "000000001", "270104", "0801");
        assertTrue(ack.contains("AK9*R*2*1*0*5~"), ack);
    }

    @Test
    void aCutOffFileGetsTa1Code023() {
        String whole = order();
        for (int length : new int[] {40, whole.indexOf("PO1") + 5, whole.indexOf("IEA")}) {
            X12Fault fault = assertThrows(X12Fault.class, () -> X12.read(whole.substring(0, length)));
            assertEquals("023", fault.noteCode(), "cut at " + length);
        }
        String ta1 = X12.interchangeAck("000000101", "270104", "0801", "023");
        assertTrue(ta1.contains("TA1*000000101*270104*0801*R*023~"), ta1);
    }

    @Test
    void controlNumbersThatDoNotMatchGetTa1Code001() {
        X12Fault fault = assertThrows(X12Fault.class,
                () -> X12.read(order().replace("IEA*1*000000101", "IEA*1*000000999")));
        assertEquals("001", fault.noteCode());
    }
}
