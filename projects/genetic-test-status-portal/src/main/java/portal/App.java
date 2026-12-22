package portal;

import java.net.URI;
import java.time.Clock;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
public class App {
    public static void main(String[] args) {
        useDatabaseUrl(System.getenv("DATABASE_URL"));
        SpringApplication.run(App.class, args);
    }

    static void useDatabaseUrl(String url) {
        if (url == null || url.isBlank()) return;
        URI u = URI.create(url);
        String[] login = u.getUserInfo().split(":", 2);
        String query = u.getQuery() == null ? "" : "?" + u.getQuery();
        System.setProperty("spring.datasource.url",
                "jdbc:postgresql://" + u.getHost() + ":" + (u.getPort() < 0 ? 5432 : u.getPort()) + u.getPath() + query);
        System.setProperty("spring.datasource.username", login[0]);
        System.setProperty("spring.datasource.password", login.length > 1 ? login[1] : "");
    }

    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
