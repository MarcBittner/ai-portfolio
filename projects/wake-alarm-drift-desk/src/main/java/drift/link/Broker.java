package drift.link;

import io.moquette.broker.Server;
import io.moquette.broker.config.IConfig;
import io.moquette.broker.config.MemoryConfig;
import jakarta.annotation.PreDestroy;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.util.Properties;

/** A real MQTT broker inside the process, bound to localhost. Cloud and devices only meet here. */
@Component
public class Broker {
    private final Server server = new Server();
    private final String url;

    public Broker(@Value("${desk.mqtt-port}") int port) throws IOException {
        Properties p = new Properties();
        p.setProperty(IConfig.HOST_PROPERTY_NAME, "127.0.0.1");
        p.setProperty(IConfig.PORT_PROPERTY_NAME, String.valueOf(port));
        p.setProperty(IConfig.PERSISTENCE_ENABLED_PROPERTY_NAME, "false");
        p.setProperty(IConfig.ENABLE_TELEMETRY_NAME, "false");
        p.setProperty(IConfig.ALLOW_ANONYMOUS_PROPERTY_NAME, "true");
        server.startServer(new MemoryConfig(p));
        url = "tcp://127.0.0.1:" + port;
    }

    public String url() {
        return url;
    }

    @PreDestroy
    void stop() {
        server.stopServer();
    }
}
