package drift

import groovy.json.JsonOutput
import groovy.json.JsonSlurper
import org.springframework.boot.SpringApplication
import org.springframework.context.ConfigurableApplicationContext
import spock.lang.Shared
import spock.lang.Specification

import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import java.util.concurrent.Callable
import java.util.concurrent.Executors

/** The whole app over HTTP, with its own MQTT broker and simulated devices. */
class DeskSpec extends Specification {

    @Shared ConfigurableApplicationContext app
    @Shared HttpClient http = HttpClient.newHttpClient()
    @Shared String base

    def setupSpec() {
        def port = new ServerSocket(0).withCloseable { it.localPort }
        app = SpringApplication.run(App, '--server.port=0', "--desk.mqtt-port=$port", '--desk.retry-millis=250')
        base = "http://127.0.0.1:${app.environment.getProperty('local.server.port')}"
    }

    def cleanupSpec() {
        app?.close()
    }

    def setup() {
        assert post('/api/reset').status == 202
    }

    def call(HttpRequest.Builder b) {
        def r = http.send(b.build(), HttpResponse.BodyHandlers.ofString())
        [status: r.statusCode(), body: r.body() ? new JsonSlurper().parseText(r.body()) : null]
    }

    def get(String path) { call(HttpRequest.newBuilder(URI.create(base + path))) }

    def post(String path, Object body = null) {
        call(HttpRequest.newBuilder(URI.create(base + path)).header('Content-Type', body instanceof String ? 'text/plain' : 'application/json')
            .POST(body == null ? HttpRequest.BodyPublishers.noBody() : HttpRequest.BodyPublishers.ofString(body instanceof String ? body : JsonOutput.toJson(body))))
    }

    def row(String id) { get("/api/devices/$id").body.row }

    def trace(String id) { get("/api/devices/$id").body.trace*.text }

    void eventually(Closure<Boolean> check) {
        def until = System.currentTimeMillis() + 6000
        while (!check()) {
            assert System.currentTimeMillis() < until: 'did not happen within 6 s'
            sleep(40)
        }
    }

    def network(String id, boolean online, String fault = 'NONE') { assert post("/api/devices/$id/network", [online: online, fault: fault]).status == 202 }

    def "the evening starts with eight alarms that go wrong tonight and two later in the week"() {
        when:
        def board = get('/api/board').body.board

        then:
        [board.tonight, board.later, board.fine] == [8, 2, 14]
        board.rows.findAll { it.group == 'TONIGHT' }.collectEntries { [it.id, [it.cause, it.verdict]] } == [
            'BD-2041': ['CLOCK_CHANGE', 'LATE'], 'BD-2077': ['CLOCK_CHANGE', 'LATE'], 'BD-3015': ['NOT_CONFIRMED', 'LATE'],
            'BD-2093': ['ROLLED_BACK', 'EARLY'], 'BD-3120': ['OFFLINE', 'SILENT'], 'BD-3188': ['BOTH_CHANGED', 'SILENT'],
            'BD-2110': ['NOT_CONFIRMED', 'UNWANTED'], 'BD-3202': ['HALF_APPLIED', 'SILENT']]
        board.rows.find { it.id == 'BD-2041' }.outcome == 'Rings 1 h late, at 07:30 instead of 06:30'
    }

    def "a repair is done when the device reports it, and a lost answer is tried again"() {
        given:
        network('BD-2041', true, 'LOSE_NEXT_ANSWER')

        when:
        post('/api/devices/BD-2041/repair')

        then:
        eventually { row('BD-2041').delivery == 'CONFIRMED' }
        row('BD-2041').group == 'FINE'
        trace('BD-2041').count { it.startsWith('Try ') } == 2
    }

    def "an old message that arrives after the repair is noticed and overruled"() {
        given:
        network('BD-2093', true, 'OLD_MESSAGE_LATE')

        when:
        post('/api/devices/BD-2093/repair')

        then:
        eventually { trace('BD-2093').any { it.contains('wrong again') } && row('BD-2093').delivery == 'CONFIRMED' }
        row('BD-2093').verdict == 'RIGHT'
    }

    def "newer firmware refuses the old message itself"() {
        given:
        network('BD-3015', true, 'OLD_MESSAGE_LATE')

        when:
        post('/api/devices/BD-3015/repair')

        then:
        eventually { trace('BD-3015').any { it.startsWith('Ignored an older message') } }
        row('BD-3015').delivery == 'CONFIRMED'
    }

    def "a silent device is given up after four tries and its customer is warned"() {
        given:
        network('BD-3202', true, 'LOSE_EVERYTHING')

        when:
        post('/api/devices/BD-3202/repair')

        then:
        eventually { row('BD-3202').delivery == 'WAITING' }
        trace('BD-3202').count { it.startsWith('Try ') } == 4
        row('BD-3202').warned.contains('will not ring at 06:20')
    }

    def "an offline device warns the customer; back online it brings its own change, and the safe merge rings first"() {
        when:
        def action = post('/api/devices/BD-3120/repair').body.action

        then:
        action == 'WARN'
        row('BD-3120').warned.contains('will not ring at 06:00')

        when:
        network('BD-3120', true)
        eventually { row('BD-3120').cause == 'BOTH_CHANGED' }
        def merge = get('/api/devices/BD-3120').body.merge

        then: 'nothing was sent over the change made at the bedside'
        !trace('BD-3120').any { it.startsWith('Try ') }
        merge.fields.find { it.name == 'Wake time' }.result == '06:00'
        merge.fields.find { it.name == 'Alarm' }.result == 'on'

        when:
        post('/api/devices/BD-3120/decide', [choice: 'SAFE'])

        then:
        eventually { row('BD-3120').delivery == 'CONFIRMED' }
        row('BD-3120').verdict == 'RIGHT'
        row('BD-3120').warned == null
        trace('BD-3120').any { it.startsWith('Customer told') }

        and: 'a second visitor who decides the same thing late is told so'
        post('/api/devices/BD-3120/decide', [choice: 'DEVICE']).status == 409
    }

    def "a change on the device alone is adopted, also twice in a row"() {
        when:
        post('/api/devices/BD-3007/button-edit', [wake: '05:40', on: true])
        post('/api/devices/BD-3007/button-edit', [wake: '05:50', on: true])

        then:
        eventually { row('BD-3007').delivery == 'CONFIRMED' && row('BD-3007').wantedAt == '05:50' }
        row('BD-3007').verdict == 'RIGHT'
    }

    def "repair everything, run the night, and every device that could be reached rings on time"() {
        when: 'without a repair'
        def night = post('/api/night').body

        then: 'the devices do what was predicted, except the one whose buttons were used while it was offline'
        night.wrong == 8
        night.devices.findAll { !it.asPredicted }*.id == ['BD-3120']

        when: 'the same evening again, repaired'
        post('/api/reset')
        def all = post('/api/repair-all').body
        post('/api/devices/BD-3188/decide', [choice: 'SAFE'])
        night = post('/api/night').body

        then:
        all == [sent: 9, warned: 1, toDecide: 1, waiting: 0]
        night.devices.findAll { it.kind != 'RIGHT' }*.id == ['BD-3120']
        night.asPredicted == 23
        get('/api/board').body.board.clock == 'Sunday 14 March 2027, 12:00 Pacific'
    }

    def "two visitors editing the same alarm: the second is told, not overwritten"() {
        given:
        def edit = { String wake -> [basedOn: 2, wake: wake, days: ['SUNDAY'], on: true, zone: 'America/Denver'] }
        def pool = Executors.newFixedThreadPool(2)

        when:
        def codes = pool.invokeAll(['06:00', '06:05'].collect { w -> { -> post('/api/devices/BD-3007/phone-edit', edit(w)).status } as Callable })*.get()

        then:
        codes.sort() == [202, 409]

        cleanup:
        pool.shutdown()
    }

    def "resets, repairs and reports at the same time never break a request"() {
        given:
        def pool = Executors.newFixedThreadPool(6)
        def work = (1..90).collect { n ->
            { -> n % 9 == 0 ? post('/api/reset').status : n % 3 == 0 ? post('/api/repair-all').status : post('/api/devices/BD-2041/repair').status } as Callable
        }

        expect:
        pool.invokeAll(work)*.get().every { it in [200, 202, 409] }

        cleanup:
        pool.shutdown()
    }

    def "bad input is refused with a reason: #why"() {
        when:
        def r = post(path, body)

        then:
        r.status == status
        r.body.error

        where:
        why              | path                               | body                                                                        || status
        'unknown device' | '/api/devices/BD-1/repair'         | null                                                                        || 404
        'unknown zone'   | '/api/devices/BD-3007/phone-edit'  | [basedOn: 2, wake: '06:00', days: ['MONDAY'], on: true, zone: 'Mars/Base'] || 422
        'no day'         | '/api/devices/BD-3007/phone-edit'  | [basedOn: 2, wake: '06:00', days: [], on: true, zone: 'America/Denver']    || 422
        'no time'        | '/api/devices/BD-3007/button-edit' | [on: true]                                                                  || 422
        'not a time'     | '/api/devices/BD-3007/button-edit' | [wake: '25:00', on: true]                                                   || 422
        'null day'       | '/api/devices/BD-3007/phone-edit'  | [basedOn: 2, wake: '06:00', days: [null], on: true, zone: 'America/Denver'] || 422
        'not JSON'       | '/api/check'                       | '{"state": '                                                                || 422
        'no report'      | '/api/check'                       | '{"state": {"desired": {}}}'                                                || 422
    }

    def "a pasted device state is judged by the same rules, also for another night"() {
        when:
        def r = post('/api/check', '''{"device": "mine", "now": "2027-11-06T13:45:00Z", "state": {
            "desired":  {"revision": 3, "wakeTime": "06:30", "days": ["SAT", "SUN"], "enabled": true, "zone": "America/Los_Angeles"},
            "reported": {"revision": 3, "wakeTime": "06:30", "days": ["SAT", "SUN"], "enabled": true, "utcOffsetMinutes": -420}}}''')

        then:
        r.status == 200
        r.body[0].outcome == 'Rings 1 h early, at 05:30 instead of 06:30'
        r.body[0].action == 'WAIT'
        r.body[0].notes[0].contains('extra time at Sat 07:30')
    }
}
