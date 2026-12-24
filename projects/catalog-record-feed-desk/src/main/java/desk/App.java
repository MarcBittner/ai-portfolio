package desk;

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
        if (url == null || url.isBlank()) {
            return;
        }
        URI uri = URI.create(url);
        String[] login = uri.getUserInfo().split(":", 2);
        int port = uri.getPort() < 0 ? 5432 : uri.getPort();
        String query = uri.getRawQuery() == null ? "" : "?" + uri.getRawQuery();
        System.setProperty("spring.datasource.url",
                "jdbc:postgresql://" + uri.getHost() + ":" + port + uri.getPath() + query);
        System.setProperty("spring.datasource.username", login[0]);
        System.setProperty("spring.datasource.password", login.length > 1 ? login[1] : "");
    }
}
