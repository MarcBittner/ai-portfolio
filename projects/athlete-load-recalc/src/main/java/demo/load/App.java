package demo.load;

import com.zaxxer.hikari.HikariDataSource;
import java.net.URI;
import javax.sql.DataSource;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class App {
    public static void main(String[] args) {
        SpringApplication.run(App.class, args);
    }

    @Bean
    DataSource dataSource() {
        String url = System.getenv("DATABASE_URL");
        URI u = URI.create(url == null ? "postgres://app:app@127.0.0.1:5432/app" : url);
        HikariDataSource ds = new HikariDataSource();
        ds.setJdbcUrl("jdbc:postgresql://" + u.getHost() + ":" + (u.getPort() < 0 ? 5432 : u.getPort()) + u.getPath()
                + "?reWriteBatchedInserts=true");
        if (u.getUserInfo() != null) {
            String[] who = u.getUserInfo().split(":", 2);
            ds.setUsername(who[0]);
            ds.setPassword(who.length > 1 ? who[1] : "");
        }
        ds.setMaximumPoolSize(6);
        return ds;
    }
}
