package platform;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;
import org.apache.flink.api.common.functions.AggregateFunction;
import org.apache.flink.api.common.restartstrategy.RestartStrategies;
import org.apache.flink.configuration.Configuration;
import org.apache.flink.configuration.MemorySize;
import org.apache.flink.configuration.RestOptions;
import org.apache.flink.configuration.TaskManagerOptions;
import org.apache.flink.runtime.minicluster.MiniCluster;
import org.apache.flink.runtime.minicluster.MiniClusterConfiguration;
import org.apache.flink.streaming.api.environment.StreamExecutionEnvironment;
import org.apache.flink.streaming.api.functions.sink.RichSinkFunction;
import org.apache.flink.streaming.api.functions.windowing.ProcessWindowFunction;
import org.apache.flink.streaming.api.windowing.assigners.TumblingEventTimeWindows;
import org.apache.flink.streaming.api.windowing.time.Time;
import org.apache.flink.streaming.api.windowing.windows.TimeWindow;
import org.apache.flink.util.Collector;
import org.apache.flink.util.OutputTag;

/** One tenant's job: its own Flink job, keyed state, checkpoints and restart budget. */
public final class TenantJob {
    public static final int WINDOW_SEC = 10;

    private static MiniCluster shared;

    /** One long-lived cluster: starting one per job grows memory until a small container is killed. */
    private static synchronized MiniCluster cluster() throws Exception {
        if (shared == null) {
            Configuration conf = new Configuration();
            conf.set(TaskManagerOptions.NETWORK_MEMORY_MIN, MemorySize.ofMebiBytes(8));
            conf.set(TaskManagerOptions.NETWORK_MEMORY_MAX, MemorySize.ofMebiBytes(8));
            conf.set(TaskManagerOptions.MANAGED_MEMORY_SIZE, MemorySize.ofMebiBytes(16));
            conf.set(RestOptions.BIND_PORT, "0");
            MiniCluster c = new MiniCluster(new MiniClusterConfiguration.Builder()
                    .setConfiguration(conf).setNumTaskManagers(1).setNumSlotsPerTaskManager(2).build());
            c.start();
            shared = c;
        }
        return shared;
    }

    static Run execute(Tenant tenant, int events, int boundSec, int checkpointMs, int crashAt) throws Exception {
        String runId = UUID.randomUUID().toString();
        Run run = new Run();
        Run.ACTIVE.put(runId, run);
        try {
            StreamExecutionEnvironment env = StreamExecutionEnvironment.getExecutionEnvironment();
            env.setParallelism(2);
            env.enableCheckpointing(checkpointMs);
            env.setRestartStrategy(RestartStrategies.fixedDelayRestart(1, 100));

            OutputTag<Event> late = new OutputTag<>("late") {};
            var windows = env
                    .addSource(new ReplayableLogSource(runId, tenant.seed(), events, boundSec * 1000L, crashAt))
                    .setParallelism(1).name(tenant.id() + " source").uid("source")
                    .keyBy(e -> e.show)
                    .window(TumblingEventTimeWindows.of(Time.seconds(WINDOW_SEC)))
                    .sideOutputLateData(late)
                    .aggregate(new Totals(), new Stamp())
                    .name("10s window").uid("window");
            windows.addSink(new UpsertSink(runId)).setParallelism(1).name("upsert sink");
            windows.getSideOutput(late).addSink(new LateSink(runId)).setParallelism(1).name("late sink");
            cluster().executeJobBlocking(env.getStreamGraph().getJobGraph());
            return run;
        } finally {
            Run.ACTIVE.remove(runId);
        }
    }

    /** Runs the job clean, then again with an injected failure, and compares the sinks. */
    public static Map<String, Object> drill(Tenant tenant, int events, int boundSec, int checkpointMs, int crashAt) throws Exception {
        Run clean = execute(tenant, events, boundSec, checkpointMs, 0);
        Run crashed = execute(tenant, events, boundSec, checkpointMs, crashAt);

        Map<String, String> a = new TreeMap<>();
        clean.sink.forEach((k, w) -> a.put(k, w.value()));
        Map<String, String> b = new TreeMap<>();
        crashed.sink.forEach((k, w) -> b.put(k, w.value()));

        long recoveryMs = (crashed.recoveredAtNanos.get() - crashed.crashedAtNanos.get()) / 1_000_000;
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("tenant", tenant.id());
        out.put("events", events);
        out.put("boundSec", boundSec);
        out.put("checkpointMs", checkpointMs);
        out.put("checkpointsCompleted", crashed.checkpoints.get());
        out.put("crashedAtOffset", crashed.crashedAtOffset.get());
        out.put("restoredOffset", crashed.restoredOffset.get());
        out.put("replayedEvents", crashed.crashedAtOffset.get() - crashed.restoredOffset.get());
        out.put("restores", crashed.restores.get());
        out.put("recoveryMs", recoveryMs);
        out.put("windows", b.size());
        out.put("sinkWrites", crashed.writes.get());
        out.put("rewrittenWindows", crashed.writes.get() - b.size());
        out.put("matchesCleanRun", a.equals(b) && clean.late.equals(crashed.late));
        out.put("lateEvents", clean.late.size());
        out.put("slo", Slo.evaluate(tenant, events, clean.late.size(), boundSec, recoveryMs));
        List<Window> rows = new ArrayList<>(crashed.sink.values());
        rows.sort((x, y) -> x.end != y.end ? Long.compare(y.end, x.end) : x.show.compareTo(y.show));
        out.put("serving", rows.subList(0, Math.min(8, rows.size())));
        return out;
    }

    static final class Totals implements AggregateFunction<Event, double[], double[]> {
        public double[] createAccumulator() {
            return new double[3];
        }

        public double[] add(Event e, double[] acc) {
            return new double[] {acc[0] + 1, acc[1] + e.amount, Math.max(acc[2], e.amount)};
        }

        public double[] getResult(double[] acc) {
            return acc;
        }

        public double[] merge(double[] x, double[] y) {
            return new double[] {x[0] + y[0], x[1] + y[1], Math.max(x[2], y[2])};
        }
    }

    static final class Stamp extends ProcessWindowFunction<double[], Window, String, TimeWindow> {
        @Override
        public void process(String show, Context context, Iterable<double[]> in, Collector<Window> out) {
            double[] acc = in.iterator().next();
            out.collect(new Window(show, context.window().getEnd(), (long) acc[0], acc[1], acc[2]));
        }
    }

    static final class UpsertSink extends RichSinkFunction<Window> {
        private final String runId;

        UpsertSink(String runId) {
            this.runId = runId;
        }

        @Override
        public void invoke(Window w, Context context) {
            Run run = Run.ACTIVE.get(runId);
            run.writes.incrementAndGet();
            run.sink.put(w.key(), w);
        }
    }

    static final class LateSink extends RichSinkFunction<Event> {
        private final String runId;

        LateSink(String runId) {
            this.runId = runId;
        }

        @Override
        public void invoke(Event e, Context context) {
            Run.ACTIVE.get(runId).late.add(e.id);
        }
    }
}
