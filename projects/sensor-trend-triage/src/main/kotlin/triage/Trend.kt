package triage

import java.lang.management.ManagementFactory
import java.sql.Timestamp

data class Point(val sensor: Int, val time: Long, val avg: Double, val low: Double, val high: Double)

data class Span(val name: String, val startMs: Double, val ms: Double)

class Trace {
    private val origin = System.nanoTime()
    val spans = mutableListOf<Span>()

    fun <T> span(name: String, block: () -> T): T {
        val start = System.nanoTime()
        return block().also { spans += Span(name, (start - origin) / 1e6, (System.nanoTime() - start) / 1e6) }
    }

    fun elapsedMs() = (System.nanoTime() - origin) / 1e6
}

data class Result(
    val points: List<Point>,
    val body: String,
    val spans: List<Span>,
    val totalMs: Double,
    val rowsFromDb: Int,
    val allocatedKb: Long,
)

private data class Reading(val sensor: Int, val time: Timestamp, val value: Double)

private val threads = ManagementFactory.getThreadMXBean() as com.sun.management.ThreadMXBean

private fun allocated() = threads.getThreadAllocatedBytes(Thread.currentThread().id)

fun downsample(readings: List<Triple<Int, Long, Double>>, bucketSeconds: Long): List<Point> =
    readings.groupBy { it.first to Math.floorDiv(it.second, bucketSeconds) * bucketSeconds }
        .map { (key, rows) ->
            val values = rows.map { it.third }
            Point(key.first, key.second, values.average(), values.min(), values.max())
        }
        .sortedWith(compareBy({ it.sensor }, { it.time }))

fun runCase(db: Db, case: Case, version: Version): Result {
    val trace = Trace()
    val before = allocated()
    val kotlinPath = version == Version.CURRENT && case.downsampleInKotlin
    val connection = trace.span("wait for a database connection") { db.borrow() }
    var rows = 0
    val points = db.withConnection(connection) { c ->
        c.prepareStatement(case.sql(version)).use { st ->
            val rs = trace.span("SQL query: run and receive") { st.executeQuery() }
            if (kotlinPath) {
                val readings = trace.span("turn rows into Kotlin objects") {
                    buildList { while (rs.next()) add(Reading(rs.getInt(1), rs.getTimestamp(2), rs.getDouble(3))) }
                }
                rows = readings.size
                trace.span("downsample in Kotlin") {
                    downsample(readings.map { Triple(it.sensor, it.time.time / 1000, it.value) }, case.bucketSeconds)
                }
            } else {
                trace.span("turn rows into Kotlin objects") {
                    buildList {
                        while (rs.next()) {
                            add(Point(rs.getInt(1), rs.getTimestamp(2).time / 1000, rs.getDouble(3), rs.getDouble(4), rs.getDouble(5)))
                        }
                    }.also { rows = it.size }
                }
            }
        }
    }
    val body = trace.span("write JSON") {
        Json.write(points.map { listOf(it.sensor, it.time, round(it.avg), round(it.low), round(it.high)) })
    }
    return Result(points, body, trace.spans, trace.elapsedMs(), rows, (allocated() - before) / 1024)
}

fun round(v: Double) = Math.round(v * 1000) / 1000.0

data class Plan(val text: String, val pages: Int, val rowsRemovedByFilter: Long, val fullScan: Boolean)

private val buffers = Regex("""Buffers: shared (?:hit=(\d+))?\s*(?:read=(\d+))?""")
private val removed = Regex("""Rows Removed by Filter: (\d+)""")

private val fullScanOfReadings = Regex("""Seq Scan on samples(_by_sensor)?\b""")

fun parsePlan(lines: List<String>): Plan {
    val planning = lines.indexOfFirst { it.startsWith("Planning") }.let { if (it == -1) lines.size else it }
    val body = lines.subList(0, planning)
    // The first Buffers line belongs to the top node and already includes its children.
    val top = body.firstNotNullOfOrNull { buffers.find(it) }
    val pages = top?.groupValues?.drop(1)?.sumOf { it.toIntOrNull() ?: 0 } ?: 0
    return Plan(
        text = lines.joinToString("\n"),
        pages = pages,
        rowsRemovedByFilter = body.sumOf { removed.find(it)?.groupValues?.get(1)?.toLong() ?: 0 },
        fullScan = body.any { fullScanOfReadings.containsMatchIn(it) },
    )
}

fun explain(db: Db, case: Case, version: Version): Plan = db.use { c ->
    c.createStatement().use { st ->
        st.executeQuery("EXPLAIN (ANALYZE, BUFFERS) " + case.sql(version)).use { rs ->
            parsePlan(buildList { while (rs.next()) add(rs.getString(1)) })
        }
    }
}
