package ringcheck.shadow;

/** Topic names follow the AWS IoT device shadow. Presence is an ordinary topic fed by the device's last will. */
public final class Topics {
    public static final String GET = "/shadow/get";
    public static final String GOT = "/shadow/get/accepted";
    public static final String UPDATE = "/shadow/update";
    public static final String DELTA = "/shadow/update/delta";
    public static final String PRESENCE = "/presence";
    private static final String ROOT = "$aws/things/";

    private Topics() {}

    public static String of(String thing, String suffix) {
        return ROOT + thing + suffix;
    }

    static String thingOf(String topic) {
        return topic.substring(ROOT.length(), topic.indexOf('/', ROOT.length()));
    }

    static String suffixOf(String topic) {
        return topic.substring(topic.indexOf('/', ROOT.length()));
    }
}
