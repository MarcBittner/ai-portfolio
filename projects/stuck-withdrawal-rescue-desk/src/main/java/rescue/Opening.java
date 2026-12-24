package rescue;

import org.springframework.context.SmartLifecycle;
import org.springframework.stereotype.Component;

/** Loads the sample before the web server opens its port, so the first visitor cannot arrive at an empty desk. */
@Component
class Opening implements SmartLifecycle {
    private final Desk desk;
    private boolean open;

    Opening(Desk desk) { this.desk = desk; }

    @Override
    public void start() {
        desk.reset();
        open = true;
    }

    @Override
    public void stop() { open = false; }

    @Override
    public boolean isRunning() { return open; }

    @Override
    public int getPhase() { return 0; }
}
