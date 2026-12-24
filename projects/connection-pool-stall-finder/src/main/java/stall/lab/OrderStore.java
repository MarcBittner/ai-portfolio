package stall.lab;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;

class OrderStore {

  private static final RowMapper<Order> ORDER = (rs, n) ->
      new Order(rs.getInt("id"), rs.getInt("amount"), rs.getInt("version"), rs.getInt("blocked") == 1);

  private final JdbcTemplate jdbc;

  OrderStore(JdbcTemplate jdbc) {
    this.jdbc = jdbc;
  }

  Order read(int id) {
    return jdbc.queryForObject("SELECT id, amount, version, blocked FROM orders WHERE id = ?", ORDER, id);
  }

  Order lock(int id) {
    return jdbc.queryForObject("SELECT id, amount, version, blocked FROM orders WHERE id = ? FOR UPDATE", ORDER, id);
  }

  void decide(int id, boolean approved) {
    jdbc.update("UPDATE orders SET status = ?, version = version + 1 WHERE id = ?", approved ? "APPROVED" : "DECLINED", id);
  }

  /** Writes only when the row is still the one that was checked. */
  boolean decideUnchanged(Order seen, boolean approved) {
    return jdbc.update("UPDATE orders SET status = ?, version = version + 1 WHERE id = ? AND version = ?",
        approved ? "APPROVED" : "DECLINED", seen.id(), seen.version()) == 1;
  }

  void audit(int id) {
    jdbc.update("INSERT INTO audit_log (order_id) VALUES (?)", id);
  }

  int open() {
    return jdbc.queryForObject("SELECT COUNT(*) FROM orders WHERE status = 'NEW'", Integer.class);
  }
}
