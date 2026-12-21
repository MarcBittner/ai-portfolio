package ledger;

import java.sql.Connection;
import java.sql.SQLException;
import org.h2.api.Trigger;

public class NoMutate implements Trigger {
    @Override
    public void fire(Connection conn, Object[] oldRow, Object[] newRow) throws SQLException {
        throw new SQLException("ledger entries are append-only: post a reversing transaction instead", "P0001");
    }
}
