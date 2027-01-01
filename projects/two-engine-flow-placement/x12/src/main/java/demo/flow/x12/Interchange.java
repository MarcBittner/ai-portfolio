package demo.flow.x12;

import java.util.List;

/** One ISA envelope holding one functional group, which is all these flows send. */
public record Interchange(String sender, String receiver, String date, String time, String control,
        String functionalCode, String groupControl, List<Transaction> sets) {
}
