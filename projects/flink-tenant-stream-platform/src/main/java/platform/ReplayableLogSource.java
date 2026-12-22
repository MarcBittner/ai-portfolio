package platform;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.apache.flink.api.common.state.CheckpointListener;
import org.apache.flink.api.common.state.ListState;
import org.apache.flink.api.common.state.ListStateDescriptor;
import org.apache.flink.runtime.state.FunctionInitializationContext;
import org.apache.flink.runtime.state.FunctionSnapshotContext;
import org.apache.flink.streaming.api.checkpoint.CheckpointedFunction;
import org.apache.flink.streaming.api.functions.source.RichSourceFunction;
import org.apache.flink.streaming.api.watermark.Watermark;

/**
 * Stands in for one Kafka partition: offsets are checkpointed and replayed. The highest event time is
 * checkpointed too, otherwise the watermark restarts from zero and a replay can rewrite a closed window.
 */
final class ReplayableLogSource extends RichSourceFunction<Event> implements CheckpointedFunction, CheckpointListener {
    private static final int AFTER_CHECKPOINT = 250;

    private final String runId;
    private final long seed;
    private final int count;
    private final long boundMs;
    private final int crashAt;

    private transient ListState<long[]> state;
    private final Map<Long, Integer> pending = new HashMap<>();
    private int offset;
    private long maxTs;
    private boolean restored;
    private volatile boolean running = true;

    ReplayableLogSource(String runId, long seed, int count, long boundMs, int crashAt) {
        this.runId = runId;
        this.seed = seed;
        this.count = count;
        this.boundMs = boundMs;
        this.crashAt = crashAt;
    }

    @Override
    public void initializeState(FunctionInitializationContext context) throws Exception {
        state = context.getOperatorStateStore().getListState(new ListStateDescriptor<>("offset", long[].class));
        if (context.isRestored()) {
            for (long[] s : state.get()) {
                offset = (int) s[0];
                maxTs = s[1];
            }
            restored = true;
            Run run = Run.ACTIVE.get(runId);
            run.restores.incrementAndGet();
            run.restoredOffset.set(offset);
        }
    }

    @Override
    public void snapshotState(FunctionSnapshotContext context) throws Exception {
        pending.put(context.getCheckpointId(), offset);
        state.clear();
        state.add(new long[] {offset, maxTs});
    }

    @Override
    public void notifyCheckpointComplete(long checkpointId) {
        Integer done = pending.remove(checkpointId);
        if (done != null) {
            Run run = Run.ACTIVE.get(runId);
            run.checkpoints.incrementAndGet();
            run.checkpointedOffset.set(done);
        }
    }

    @Override
    public void run(SourceContext<Event> ctx) throws Exception {
        List<Event> log = Event.log(seed, count);
        Run run = Run.ACTIVE.get(runId);
        if (restored) {
            synchronized (ctx.getCheckpointLock()) {
                ctx.emitWatermark(new Watermark(maxTs - boundMs - 1));
            }
        }
        boolean crashPlanned = crashAt > 0 && !restored;
        while (running && offset < log.size()) {
            if (crashPlanned && offset >= crashAt) {
                // Fail only once a checkpoint covers part of the log, then run past it so there is something to replay.
                while (running && run.checkpointedOffset.get() == 0) {
                    Thread.sleep(5);
                }
                int stopAt = Math.min(log.size() - 1, offset + AFTER_CHECKPOINT);
                while (offset < stopAt) {
                    emit(ctx, log, run);
                }
                run.crashedAtOffset.set(offset);
                run.crashedAtNanos.set(System.nanoTime());
                throw new IllegalStateException("injected task failure");
            }
            emit(ctx, log, run);
            if (crashAt > 0 && run.crashedAtOffset.get() >= 0 && offset >= run.crashedAtOffset.get()) {
                run.recoveredAtNanos.compareAndSet(0, System.nanoTime());
            }
            if (offset % 50 == 0) {
                Thread.sleep(10);
            }
        }
    }

    private void emit(SourceContext<Event> ctx, List<Event> log, Run run) {
        synchronized (ctx.getCheckpointLock()) {
            Event e = log.get(offset);
            maxTs = Math.max(maxTs, e.ts);
            ctx.collectWithTimestamp(e, e.ts);
            ctx.emitWatermark(new Watermark(maxTs - boundMs - 1));
            offset++;
            run.emitted.incrementAndGet();
        }
    }

    @Override
    public void cancel() {
        running = false;
    }
}
