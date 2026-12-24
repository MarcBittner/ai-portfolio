package triage

import java.util.concurrent.Callable
import java.util.concurrent.Executors
import kotlin.math.ceil

const val REQUESTS = 12
const val CONCURRENCY = 2

data class LoadResult(val p50: Double, val p95: Double, val p99: Double, val max: Double, val wallMs: Double, val targetMs: Int) {
    val met get() = p95 <= targetMs
}

/** Nearest rank: the smallest sample with at least q of all samples at or below it. */
fun percentile(sorted: List<Double>, q: Double): Double {
    require(sorted.isNotEmpty())
    return sorted[(ceil(q * sorted.size).toInt() - 1).coerceIn(0, sorted.size - 1)]
}

fun summarize(latencies: List<Double>, wallMs: Double, targetMs: Int): LoadResult {
    val s = latencies.sorted()
    return LoadResult(percentile(s, 0.50), percentile(s, 0.95), percentile(s, 0.99), s.last(), wallMs, targetMs)
}

fun loadTest(db: Db, case: Case, version: Version, targetMs: Int): LoadResult {
    val pool = Executors.newFixedThreadPool(CONCURRENCY)
    try {
        val start = System.nanoTime()
        val latencies = pool.invokeAll(List(REQUESTS) { Callable { runCase(db, case, version).totalMs } }).map { it.get() }
        return summarize(latencies, (System.nanoTime() - start) / 1e6, targetMs)
    } finally {
        pool.shutdown()
    }
}
