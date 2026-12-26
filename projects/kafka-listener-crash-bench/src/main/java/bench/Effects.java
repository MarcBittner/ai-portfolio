package bench;

import java.util.List;

/** What the code under test can do to the outside. */
interface Effects {
    Object sql(String sql, List<Object> args, boolean query, int line);

    /** Null when the broker took the message, else the reason. The caller has to look at the future to learn it. */
    String send(String topic, Object key, Object value, int line);
}
