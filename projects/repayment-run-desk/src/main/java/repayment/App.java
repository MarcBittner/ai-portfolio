package repayment;

import java.net.URI;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class App {
    public static void main(String[] args) {
        useDatabaseUrl(System.getenv("DATABASE_URL"));
        SpringApplication.run(App.class, args);
    }

    static void useDatabaseUrl(String url) {
        if (url == null || url.isBlank()) return;
        URI u = URI.create(url);
        System.setProperty("spring.datasource.url", "jdbc:postgresql://" + u.getHost() + ":"
                + (u.getPort() < 0 ? 5432 : u.getPort()) + u.getPath());
        String[] login = u.getUserInfo() == null ? new String[] {"postgres"} : u.getUserInfo().split(":", 2);
        System.setProperty("spring.datasource.username", login[0]);
        if (login.length > 1) System.setProperty("spring.datasource.password", login[1]);
    }
}
