package demo.flow.engine;

public interface Engine {

    /**
     * Maps one message to what would be sent on. The engine does not deliver: only the caller knows
     * which side is live.
     *
     * @throws Stopped when the content cannot be mapped
     */
    String run(Job job);
}
