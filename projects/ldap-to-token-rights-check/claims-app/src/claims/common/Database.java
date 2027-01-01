package claims.common;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Map;

public final class Database {
    private Database() {
    }

    public static Connection open(Map<String, Object> config) throws SQLException {
        return DriverManager.getConnection((String) config.get("db.url"));
    }
}
