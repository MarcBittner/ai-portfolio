package stall.lab;

import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.IntSupplier;
import javax.sql.DataSource;
import org.springframework.jdbc.datasource.DelegatingDataSource;
import stall.lab.LoadResult.Span;

/** Notes for each request when it waited for a connection and when it held one. */
class TimedDataSource extends DelegatingDataSource {

  record Notes(List<Span> waits, List<Span> holds) {
    Notes() {
      this(new CopyOnWriteArrayList<>(), new CopyOnWriteArrayList<>());
    }
  }

  private final ThreadLocal<Notes> current = new ThreadLocal<>();
  private final IntSupplier clock;

  TimedDataSource(DataSource pool, IntSupplier clock) {
    super(pool);
    this.clock = clock;
  }

  void follow(Notes notes) {
    current.set(notes);
  }

  @Override
  public Connection getConnection() throws SQLException {
    Notes notes = current.get();
    if (notes == null) {
      return super.getConnection();
    }
    int asked = clock.getAsInt();
    Connection real;
    try {
      real = super.getConnection();
    } finally {
      notes.waits().add(new Span(asked, clock.getAsInt()));
    }
    int got = clock.getAsInt();
    return (Connection) Proxy.newProxyInstance(getClass().getClassLoader(), new Class<?>[] {Connection.class}, (p, method, args) -> {
      if (method.getName().equals("close") && !real.isClosed()) {
        notes.holds().add(new Span(got, clock.getAsInt()));
      }
      try {
        return method.invoke(real, args);
      } catch (InvocationTargetException e) {
        throw e.getCause();
      }
    });
  }
}
