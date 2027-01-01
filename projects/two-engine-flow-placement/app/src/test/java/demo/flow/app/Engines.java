package demo.flow.app;

import demo.flow.engine.Engine;
import demo.flow.engine.Side;
import demo.flow.newer.CamelEngine;
import demo.flow.older.StepGateway;
import java.nio.file.Path;
import java.util.Map;

final class Engines {

    private static final CamelEngine NEWER = new CamelEngine();

    static Map<Side, Engine> in(Path dir) {
        return Map.of(Side.OLDER, new StepGateway(dir.resolve("waiting")), Side.NEWER, NEWER);
    }

    static Router router(Path dir, Switchboard switches) {
        return new Router(dir, in(dir), switches, new Trace(), false);
    }
}
