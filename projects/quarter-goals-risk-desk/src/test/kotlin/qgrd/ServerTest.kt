package qgrd

import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class ServerTest {
    @Test fun healthStateActionAndBriefFallback() {
        val server = start(App(Model("")), 0)
        val base = "http://127.0.0.1:${server.address.port}"
        val http = HttpClient.newHttpClient()
        fun call(method: String, path: String): HttpResponse<String> =
            http.send(
                HttpRequest.newBuilder(URI.create(base + path)).method(method, HttpRequest.BodyPublishers.noBody()).build(),
                HttpResponse.BodyHandlers.ofString(),
            )
        assertEquals(200, call("GET", "/health").statusCode())
        assertTrue(call("GET", "/api/state").body().contains("Checkout p95"))
        assertTrue(call("POST", "/api/decide?id=d1&option=a").body().contains("Decided"))
        assertTrue(call("POST", "/api/brief").body().contains("no model answered"))
        assertEquals(404, call("GET", "/nope").statusCode())
        server.stop(0)
    }
}
