package dev.playcheck;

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
        URI uri = URI.create(System.getenv().getOrDefault("DATABASE_URL", "postgres://app@127.0.0.1:5432/postgres"));
        String[] login = uri.getUserInfo().split(":", 2);
        int port = uri.getPort() < 0 ? 5432 : uri.getPort();
        String query = uri.getQuery() == null ? "" : "?" + uri.getQuery();
        return DataSourceBuilder.create()
                .url("jdbc:postgresql://" + uri.getHost() + ":" + port + uri.getPath() + query)
                .username(login[0])
                .password(login.length > 1 ? login[1] : "")
                .build();
    }
}
