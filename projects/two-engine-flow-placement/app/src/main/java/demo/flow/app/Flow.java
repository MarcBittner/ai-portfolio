package demo.flow.app;

import demo.flow.app.Facts.Answer;
import demo.flow.app.Facts.Change;
import demo.flow.app.Facts.Format;
import demo.flow.app.Facts.Protocol;
import java.util.List;

/** The six made-up flows of a made-up pump maker, all running on the older platform today. */
public enum Flow {
    ORDERS("orders", "Purchase orders from retailers", "retailers",
            new Facts(Format.X12_850, Protocol.AS2, Answer.MINUTES, 4 * Facts.KB, Change.MONTHLY),
            List.of("RETAILN", "RETAILS", "RETAILW")),
    SHIP("ship", "Shipping notices to retailers", "retailers",
            new Facts(Format.X12_856, Protocol.AS2, Answer.MINUTES, 6 * Facts.KB, Change.MONTHLY),
            List.of("RETAILN", "RETAILS", "RETAILW")),
    PRICE("price", "Price inquiries, answered at once", "customers",
            new Facts(Format.JSON, Protocol.API, Answer.NOW, 4 * Facts.KB, Change.MONTHLY),
            List.of("CUSTA", "CUSTB", "CUSTC")),
    DRAWINGS("drawings", "Nightly drawing file to a supplier", "a supplier",
            new Facts(Format.DRAWING, Protocol.SFTP, Answer.NEXT_DAY, 40 * Facts.MB, Change.YEARLY),
            List.of("SUPPLIER")),
    INVOICES("invoices", "Invoices to retailers", "retailers",
            new Facts(Format.X12_810, Protocol.AS2, Answer.NEXT_DAY, 6 * Facts.KB, Change.YEARLY),
            List.of("RETAILN", "RETAILS", "RETAILW")),
    STOCK("stock", "Stock levels every 5 minutes", "a warehouse partner",
            new Facts(Format.CSV, Protocol.SFTP, Answer.MINUTES, 200 * Facts.KB, Change.FEW_A_YEAR),
            List.of("WAREHOUSE"));

    public final String id;
    public final String title;
    public final String other;
    public final Facts facts;
    public final List<String> partners;

    Flow(String id, String title, String other, Facts facts, List<String> partners) {
        this.id = id;
        this.title = title;
        this.other = other;
        this.facts = facts;
        this.partners = partners;
    }

    public static Flow of(String id) {
        for (Flow flow : values()) {
            if (flow.id.equals(id)) {
                return flow;
            }
        }
        throw new IllegalArgumentException("There is no such flow.");
    }
}
