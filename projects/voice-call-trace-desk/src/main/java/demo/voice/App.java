package demo.voice;

import java.net.URI;
import javax.sql.DataSource;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.jdbc.DataSourceBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.datasource.init.ScriptUtils;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;

@SpringBootApplication
public class App {
    public static void main(String[] args) {
        SpringApplication.run(App.class, args);
    }

    @Bean
    DataSource dataSource() {
        String url = System.getenv("DATABASE_URL");
        URI u = URI.create(url == null ? "postgres://postgres:postgres@127.0.0.1:5432/app" : url);
        String[] login = u.getUserInfo().split(":", 2);
        DataSource ds = DataSourceBuilder.create()
            .url("jdbc:postgresql://" + u.getHost() + ":" + (u.getPort() < 0 ? 5432 : u.getPort()) + u.getPath())
            .username(login[0])
            .password(login.length > 1 ? login[1] : "")
            .build();
        var schema = new ResourceDatabasePopulator(new ClassPathResource("schema.sql"));
        schema.setSeparator(ScriptUtils.EOF_STATEMENT_SEPARATOR);
        schema.execute(ds);
        return ds;
    }
}
