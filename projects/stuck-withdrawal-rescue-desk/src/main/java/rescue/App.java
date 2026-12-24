package rescue;

import com.fasterxml.jackson.core.StreamReadConstraints;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
public class App {
    public static void main(String[] args) {
        SpringApplication.run(App.class, args);
    }

    /** Stops reading a request early: the service runs in a small memory, and no real one comes near this size. */
    @Bean
    Jackson2ObjectMapperBuilderCustomizer shortRequests() {
        return json -> json.postConfigurer(m -> m.getFactory().setStreamReadConstraints(
                StreamReadConstraints.builder().maxDocumentLength(100_000).build()));
    }
}
