package switchdesk;

import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Supplier;
import org.h2.jdbcx.JdbcConnectionPool;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

/** One H2 database in memory. The old and the new system each get their own, so no transaction can span both. */
abstract class Store {
    private static final AtomicLong NUMBER = new AtomicLong();

    private final JdbcConnectionPool pool;
    protected final JdbcClient sql;
    private final TransactionTemplate tx;

    Store(String schema) {
        pool = JdbcConnectionPool.create("jdbc:h2:mem:" + getClass().getSimpleName() + NUMBER.incrementAndGet()
            + ";DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=10000;CACHE_SIZE=1024", "sa", "");
        pool.setMaxConnections(8);
        sql = JdbcClient.create(pool);
        tx = new TransactionTemplate(new DataSourceTransactionManager(pool));
        for (String statement : schema.split(";")) {
            if (!statement.isBlank()) sql.sql(statement).update();
        }
    }

    <T> T inTransaction(Supplier<T> work) {
        return tx.execute(status -> work.get());
    }

    void close() {
        sql.sql("SHUTDOWN").update();
        pool.dispose();
    }
}
