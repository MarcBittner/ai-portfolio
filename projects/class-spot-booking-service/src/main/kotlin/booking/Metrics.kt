package booking

import jakarta.servlet.FilterChain
import jakarta.servlet.http.HttpServletRequest
import jakarta.servlet.http.HttpServletResponse
import org.slf4j.LoggerFactory
import org.springframework.stereotype.Component
import org.springframework.web.filter.OncePerRequestFilter
import java.util.UUID

data class Traffic(val requests: Int, val rejected: Int, val serverErrors: Int, val p95Ms: Double)

/** Times every booking write. Reads are left out so the page's own polling does not drown the numbers. */
@Component
class Metrics : OncePerRequestFilter() {
    private val log = LoggerFactory.getLogger(Metrics::class.java)
    private val samples = ArrayDeque<Pair<Int, Double>>()

    override fun shouldNotFilter(request: HttpServletRequest) = !request.requestURI.startsWith("/api/bookings")

    override fun doFilterInternal(request: HttpServletRequest, response: HttpServletResponse, chain: FilterChain) {
        val requestId = UUID.randomUUID().toString().take(8)
        response.setHeader("X-Request-Id", requestId)
        val start = System.nanoTime()
        var status = 500
        try {
            chain.doFilter(request, response)
            status = response.status
        } finally {
            val ms = (System.nanoTime() - start) / 1_000_000.0
            record(status, ms)
            log.info("request id={} method={} path={} status={} ms={}", requestId, request.method, request.requestURI, status, "%.1f".format(ms))
        }
    }

    @Synchronized
    fun record(status: Int, ms: Double) {
        samples.addLast(status to ms)
        if (samples.size > 200) samples.removeFirst()
    }

    @Synchronized
    fun traffic(): Traffic {
        val sorted = samples.map { it.second }.sorted()
        val p95 = if (sorted.isEmpty()) 0.0 else sorted[(sorted.size * 95 + 99) / 100 - 1]
        return Traffic(samples.size, samples.count { it.first in 400..499 }, samples.count { it.first >= 500 }, Math.round(p95 * 10) / 10.0)
    }

    @Synchronized
    fun clear() = samples.clear()
}
