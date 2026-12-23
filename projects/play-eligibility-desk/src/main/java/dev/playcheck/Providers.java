package dev.playcheck;

import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import org.springframework.stereotype.Component;

/** Stand-ins for the geolocation and watchlist vendors, with faults a visitor can switch on. */
@Component
public class Providers {
    public enum Fault { NONE, GEO_SLOW_ONCE, GEO_DOWN, WATCHLIST_DOWN }

    public record Call<T>(T value, int attempts, boolean answered) {}

    static final int MAX_ATTEMPTS = 3;
    private static final Duration TIMEOUT = Duration.ofMillis(250);
    private final ExecutorService pool = Executors.newVirtualThreadPerTaskExecutor();

    public Call<String> locate(String reportedState, Fault fault) {
        AtomicInteger tries = new AtomicInteger();
        return call(() -> {
            if (fault == Fault.GEO_DOWN) throw new IllegalStateException("503");
            if (fault == Fault.GEO_SLOW_ONCE && tries.incrementAndGet() == 1) pause(TIMEOUT.multipliedBy(4));
            return reportedState;
        });
    }

    public Call<Boolean> onWatchlist(String accountId, Fault fault) {
        return call(() -> {
            if (fault == Fault.WATCHLIST_DOWN) throw new IllegalStateException("503");
            return accountId.equals("A-1005");
        });
    }

    <T> Call<T> call(Supplier<T> vendor) {
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            CompletableFuture<T> answer = CompletableFuture.supplyAsync(vendor, pool);
            try {
                return new Call<>(answer.get(TIMEOUT.toMillis(), TimeUnit.MILLISECONDS), attempt, true);
            } catch (TimeoutException | ExecutionException e) {
                answer.cancel(true);
                if (attempt < MAX_ATTEMPTS) pause(Duration.ofMillis(50L * attempt));
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return new Call<>(null, attempt, false);
            }
        }
        return new Call<>(null, MAX_ATTEMPTS, false);
    }

    private static void pause(Duration d) {
        try {
            Thread.sleep(d);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
