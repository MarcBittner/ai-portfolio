package desk;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class Application {
    public static void main(String[] args) throws Exception {
        if (args.length == 2 && args[0].equals("review")) {
            var result = PreviewReview.review(new ObjectMapper().readTree(Files.readString(Path.of(args[1]))));
            result.findings().forEach(f -> System.out.println(f.severity() + " " + f.resource() + ": " + f.problem()));
            System.out.println(result.verdict());
            System.exit(result.blocked() ? 1 : 0);
        }
        SpringApplication.run(Application.class, args);
    }
}
