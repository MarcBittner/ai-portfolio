package rescue;

import com.zaxxer.hikari.HikariDataSource;
import java.net.URI;
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

/** Reads the postgres://user:password@host:port/name form that hosts and CI hand out. */
@Configuration
public class Database {
    @Bean
    DataSource dataSource(Environment env) {
        URI u = URI.create(env.getProperty("DATABASE_URL", "postgres://app@127.0.0.1:5432/postgres"));
        String[] login = u.getUserInfo().split(":", 2);
        var pool = new HikariDataSource();
        pool.setJdbcUrl("jdbc:postgresql://" + u.getHost() + ":" + (u.getPort() < 0 ? 5432 : u.getPort()) + u.getPath());
        pool.setUsername(login[0]);
        if (login.length > 1) pool.setPassword(login[1]);
        pool.setMaximumPoolSize(5);
        pool.setMinimumIdle(1);
        return pool;
    }
}
