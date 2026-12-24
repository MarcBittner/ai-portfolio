package triage

enum class Version(val key: String) {
    CURRENT("current"), FIXED("fixed");

    companion object {
        fun of(key: String?) = entries.find { it.key == key } ?: CURRENT
    }
}

/** A budget counts work, not time, so it gives the same answer on a laptop, a CI runner and a slow server. */
data class Budget(val maxPages: Int, val maxRows: Int)

data class Case(
    val id: String,
    val title: String,
    val complaint: String,
    val useCase: String,
    val sensors: List<Int>,
    val days: Int,
    val bucketSeconds: Long,
    val slaMs: Int,
    val budget: Budget,
    val currentSql: String,
    val fixedSql: String,
    val downsampleInKotlin: Boolean,
    val cause: String,
    val fix: String,
    val lesson: String,
) {
    fun sql(v: Version) = if (v == Version.CURRENT) currentSql else fixedSql
}

const val WINDOW_END = "timestamptz '2026-12-01 00:00:00+00'"

private fun window(days: Int, column: String = "ts") =
    "$column >= $WINDOW_END - interval '$days days' AND $column < $WINDOW_END"

private fun bucketed(table: String, sensors: String, days: Int, bucket: String) = """
    SELECT sensor_id, date_bin(interval '$bucket', ts, timestamptz '1970-01-01+00') AS bucket,
           avg(value), min(value), max(value)
    FROM $table
    WHERE sensor_id IN ($sensors) AND ${window(days)}
    GROUP BY 1, 2 ORDER BY 1, 2
""".trimIndent()

val CASES = listOf(
    Case(
        id = "reactor-trend",
        title = "Reactor 2 trend takes forever to open",
        complaint = "When I open the 30-day temperature trend on Reactor 2 I sit and wait. It is the first thing I check every shift.",
        useCase = "Open a 30-day trend for one signal",
        sensors = listOf(1), days = 30, bucketSeconds = 3600, slaMs = 1000,
        budget = Budget(maxPages = 800, maxRows = 800),
        currentSql = bucketed("samples", "1", 30, "1 hour"),
        fixedSql = bucketed("samples_by_sensor", "1", 30, "1 hour"),
        downsampleInKotlin = false,
        cause = "The table is indexed by time only, so the database reads all eight signals for the 30 days and throws seven of them away.",
        fix = "Index on (sensor_id, ts) that also carries the value, so the query reads one signal's slice from the index.",
        lesson = "Look at rows removed by filter and pages read in the plan. If both are large next to the rows returned, the index does not match the question.",
    ),
    Case(
        id = "pump-compare",
        title = "Comparing the four pumps is sluggish",
        complaint = "Putting Pumps A to D on one chart for the last week is slow, and it gets worse when two of us do it at once.",
        useCase = "Compare four signals over 7 days",
        sensors = listOf(3, 4, 5, 6), days = 7, bucketSeconds = 3600, slaMs = 1000,
        budget = Budget(maxPages = 800, maxRows = 800),
        currentSql = """
            SELECT sensor_id, ts, value
            FROM samples_by_sensor
            WHERE sensor_id IN (3,4,5,6) AND ${window(7)}
            ORDER BY sensor_id, ts
        """.trimIndent(),
        fixedSql = bucketed("samples_by_sensor", "3,4,5,6", 7, "1 hour"),
        downsampleInKotlin = true,
        cause = "The service pulls every raw reading into the JVM and averages them there, to draw a few hundred points.",
        fix = "Average into hourly buckets in SQL and send the service only the points it will draw.",
        lesson = "Compare rows sent to the service with points on screen. A large gap costs transfer, object allocation and garbage collection, and no index will close it.",
    ),
    Case(
        id = "plant-overview",
        title = "The 60-day plant overview times out in meetings",
        complaint = "I open the daily overview of every signal in the Monday review and we all watch a spinner.",
        useCase = "Daily low, average and high for every signal over 60 days",
        sensors = (1..8).toList(), days = 60, bucketSeconds = 86400, slaMs = 1000,
        budget = Budget(maxPages = 300, maxRows = 800),
        currentSql = bucketed("samples_by_sensor", "1,2,3,4,5,6,7,8", 60, "1 day"),
        fixedSql = """
            SELECT sensor_id, date_bin(interval '1 day', hour, timestamptz '1970-01-01+00') AS bucket,
                   sum(total) / sum(n), min(low), max(high)
            FROM samples_hourly
            WHERE sensor_id IN (1,2,3,4,5,6,7,8) AND ${window(60, "hour")}
            GROUP BY 1, 2 ORDER BY 1, 2
        """.trimIndent(),
        downsampleInKotlin = false,
        cause = "Every request adds up about 690,000 raw readings again, although past days never change.",
        fix = "Keep an hourly rollup (count, sum, low, high) and build the daily figures from it.",
        lesson = "When the answer is a summary of history, store the summary. Keep count and sum, not the average, so hours combine correctly.",
    ),
)

fun caseById(id: String) = CASES.find { it.id == id }
