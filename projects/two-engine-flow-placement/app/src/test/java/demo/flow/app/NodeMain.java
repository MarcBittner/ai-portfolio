package demo.flow.app;

import java.nio.file.Path;

/** One message through one process, so that a test can stop the process and start another. */
public final class NodeMain {

    public static void main(String[] args) {
        Path state = Path.of(args[0]);
        Router router = Engines.router(state, new Switchboard());
        if (args[1].equals("crash")) {
            router.afterDelivery(() -> Runtime.getRuntime().halt(9));
        }
        Inbound order = Samples.order(1, "RETAILN", "EA");
        if (args[1].equals("altered")) {
            order = new Inbound(order.messageId(), order.partner(), order.flow(),
                    order.document().replace("PO-7001", "PO-9999"));
        }
        Reply reply = router.submit(order);
        System.out.println(reply.status() + " repeat=" + reply.repeat() + " orders=" + router.deliveries().size());
        System.out.print(reply.text());
        System.exit(0);
    }
}
