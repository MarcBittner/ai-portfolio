package rescue;

import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.TraceFlags;
import io.opentelemetry.api.trace.TraceState;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.exporter.otlp.http.trace.OtlpHttpSpanExporter;
import io.opentelemetry.sdk.common.CompletableResultCode;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.IdGenerator;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.data.SpanData;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import io.opentelemetry.sdk.trace.export.SpanExporter;
import jakarta.annotation.PreDestroy;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Supplier;
import org.slf4j.MDC;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

/** One OpenTelemetry trace per withdrawal, kept for the screen and sent to a collector when one is configured. */
@Component
public class Tracing {
    public record Line(String name, String at, double ms, Map<String, String> facts, boolean failed) {}

    private static final int KEPT_PER_TRACE = 40;

    private final Map<String, ArrayDeque<Line>> lines = new ConcurrentHashMap<>();
    private final SdkTracerProvider provider;
    private final Tracer tracer;

    public Tracing(Environment env) {
        var builder = SdkTracerProvider.builder()
                .setResource(Resource.create(io.opentelemetry.api.common.Attributes.of(
                        AttributeKey.stringKey("service.name"), "stuck-withdrawal-rescue-desk")))
                .addSpanProcessor(SimpleSpanProcessor.create(new ScreenExporter()));
        String collector = env.getProperty("OTEL_EXPORTER_OTLP_ENDPOINT");
        if (collector != null && !collector.isBlank()) {
            builder.addSpanProcessor(BatchSpanProcessor.builder(
                    OtlpHttpSpanExporter.builder().setEndpoint(collector + "/v1/traces").build()).build());
        }
        provider = builder.build();
        tracer = provider.get("rescue");
    }

    static String newTraceId() { return IdGenerator.random().generateTraceId(); }

    public <T> T step(String traceId, String name, Map<String, String> facts, Supplier<T> work) {
        Context parent = Context.current();
        if (!Span.fromContext(parent).getSpanContext().getTraceId().equals(traceId)) {
            parent = Context.root().with(Span.wrap(SpanContext.createFromRemoteParent(traceId,
                    traceId.substring(0, 16), TraceFlags.getSampled(), TraceState.getDefault())));
        }
        Span span = tracer.spanBuilder(name).setParent(parent).startSpan();
        facts.forEach(span::setAttribute);
        MDC.put("traceId", traceId);
        try (var scope = span.makeCurrent()) {
            return work.get();
        } catch (RuntimeException e) {
            span.setStatus(StatusCode.ERROR, String.valueOf(e.getMessage()));
            throw e;
        } finally {
            MDC.remove("traceId");
            span.end();
        }
    }

    public List<Line> lines(String traceId) {
        var kept = lines.get(traceId);
        if (kept == null) return List.of();
        synchronized (kept) {
            return List.copyOf(kept);
        }
    }

    public void forget() { lines.clear(); }

    public void flush() { provider.forceFlush().join(5, java.util.concurrent.TimeUnit.SECONDS); }

    @PreDestroy
    void close() { provider.close(); }

    private class ScreenExporter implements SpanExporter {
        @Override
        public CompletableResultCode export(Collection<SpanData> spans) {
            for (SpanData s : spans) {
                var facts = new LinkedHashMap<String, String>();
                s.getAttributes().forEach((k, v) -> facts.put(k.getKey(), String.valueOf(v)));
                var line = new Line(s.getName(), Instant.ofEpochMilli(s.getStartEpochNanos() / 1_000_000).toString(),
                        Math.round((s.getEndEpochNanos() - s.getStartEpochNanos()) / 10_000.0) / 100.0, facts,
                        s.getStatus().getStatusCode() == StatusCode.ERROR);
                var kept = lines.computeIfAbsent(s.getTraceId(), k -> new ArrayDeque<>());
                synchronized (kept) {
                    kept.addLast(line);
                    if (kept.size() > KEPT_PER_TRACE) kept.removeFirst();
                }
            }
            return CompletableResultCode.ofSuccess();
        }

        @Override
        public CompletableResultCode flush() { return CompletableResultCode.ofSuccess(); }

        @Override
        public CompletableResultCode shutdown() { return CompletableResultCode.ofSuccess(); }
    }
}
