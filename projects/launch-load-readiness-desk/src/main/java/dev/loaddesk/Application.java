package dev.loaddesk;

import java.net.URI;
import javax.sql.DataSource;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.jdbc.DataSourceBuilder;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }

    /** Accepts the postgres://user:password@host:port/db form. */
    @Bean
    DataSource dataSource() {
        String url = System.getenv().getOrDefault("DATABASE_URL", "postgres://app@127.0.0.1:5432/postgres");
        URI uri = URI.create(url);
        String[] login = uri.getUserInfo().split(":", 2);
        int port = uri.getPort() < 0 ? 5432 : uri.getPort();
        String query = "?reWriteBatchedInserts=true" + (uri.getQuery() == null ? "" : "&" + uri.getQuery());
        return DataSourceBuilder.create()
                .url("jdbc:postgresql://" + uri.getHost() + ":" + port + uri.getPath() + query)
                .username(login[0])
                .password(login.length > 1 ? login[1] : "")
                .build();
    }

    @Bean
    EventLogs eventLogs() {
        String bootstrap = System.getenv("KAFKA_BOOTSTRAP");
        return bootstrap == null || bootstrap.isBlank() ? MemoryLog::new : partitions -> new KafkaLog(bootstrap, partitions);
    }
}
