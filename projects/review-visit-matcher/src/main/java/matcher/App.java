package matcher;

import java.net.URI;
import javax.sql.DataSource;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.jdbc.DataSourceBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
public class App {
    public static void main(String[] args) {
        SpringApplication.run(App.class, args);
    }

    @Bean
    DataSource dataSource() {
        URI url = URI.create(System.getenv().getOrDefault("DATABASE_URL", "postgres://app@127.0.0.1:5432/postgres"));
        String[] user = (url.getUserInfo() == null ? "app" : url.getUserInfo()).split(":", 2);
        int port = url.getPort() < 0 ? 5432 : url.getPort();
        return DataSourceBuilder.create()
                .url("jdbc:postgresql://" + url.getHost() + ":" + port + url.getPath())
                .username(user[0])
                .password(user.length > 1 ? user[1] : "")
                .build();
    }
}
