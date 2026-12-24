package ringcheck

import groovy.json.JsonOutput
import groovy.json.JsonSlurper
import org.springframework.boot.test.context.SpringBootContextLoader
import org.springframework.boot.test.context.SpringBootTest
import org.springframework.boot.test.web.server.LocalServerPort
import org.springframework.test.context.ContextConfiguration
import spock.lang.Specification
import spock.util.concurrent.PollingConditions

import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import java.util.concurrent.Callable
import java.util.concurrent.Executors

/** Whole path over HTTP, a real MariaDB and a real MQTT broker. */
// Spock 2.3 does not see @SpringBootTest alone as a Spring test.
@ContextConfiguration(classes = App, loader = SpringBootContextLoader)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class NightFlowSpec extends Specification {
    static final SPRING = '2027-03-13', ORDINARY = '2027-03-11'
    @LocalServerPort int port
    def soon = new PollingConditions(timeout: 15, delay: 0.1)
    def http = HttpClient.newHttpClient()

    def ask(String method, String path, Object body = null) {
        def request = HttpRequest.newBuilder(URI.create("http://localhost:$port$path")).header('Content-Type', 'application/json')
                .method(method, body == null ? HttpRequest.BodyPublishers.noBody()
                        : HttpRequest.BodyPublishers.ofString(body instanceof String ? body : JsonOutput.toJson(body))).build()
        def r = http.send(request, HttpResponse.BodyHandlers.ofString())
        [status: r.statusCode(), body: r.body() ? new JsonSlurper().parseText(r.body()) : null]
    }

    def night(String evening = SPRING) { ask('GET', "/api/night?evening=$evening").body.night }

    def row(String thing, String evening = SPRING) { night(evening).rows.find { it.thing == thing } }

    def repair(String thing, String kind) {
        ask('POST', "/api/things/$thing/repair", [evening: SPRING, repair: kind, version: row(thing).docVersion]).status
    }

    def power(String thing, boolean on) { ask('POST', "/api/things/$thing/power", [on: on]) }

    def alarms(String thing, String time, int version) {
        ask('PUT', "/api/things/$thing/alarms", [evening: SPRING, version: version, alarms: [[id: 'daily', time: time,
                days: ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY']]]])
    }

    def setup() {
        soon.eventually { assert ask('GET', '/health').status == 200 }
        assert ask('POST', '/api/reset').status == 200
        soon.eventually { assert night().rows.count { it.online } == 17 }
    }

    def "the sample night: what goes wrong is not what a version comparison says"() {
        expect:
        with(night()) {
            rows.size() == 20
            summary == [due: 19, wrong: 10, covered: 0, wrongButSynced: 7, behindButRight: 2, waiting: 0]
            rows.collectEntries { [it.thing, it.repair] }.findAll { it.value } == [
                    'bed-1012': 'RING_TIMES', 'bed-1019': 'RING_TIMES', 'bed-1026': 'RING_TIMES', 'bed-1040': 'RESEND',
                    'bed-1048': 'PHONE', 'bed-1055': 'PHONE', 'bed-1061': 'REISSUE', 'bed-1068': 'REISSUE', 'bed-1074': 'REISSUE']
        }

        and: 'on an ordinary night the old firmware does nothing wrong'
        row('bed-1012', ORDINARY).state == 'RIGHT'
        row('bed-1068', ORDINARY).state == 'RIGHT'
    }

    def "exact ring times reach the device and put the alarm right"() {
        expect:
        row('bed-1012').rings[0].words == 'rings at 07:30 instead of 06:30'
        repair('bed-1012', 'RING_TIMES') == 202
        soon.eventually {
            with(row('bed-1012')) {
                state == 'RIGHT'
                heldVersion == 8
                delivery.status == 'ARRIVED'
            }
        }

        and: 'the ordinary night two days earlier is still shown, and still right'
        row('bed-1012', ORDINARY).state == 'RIGHT'
    }

    def "a device that confirms and forgets is caught, and its firmware is not trusted again"() {
        when:
        repair('bed-1019', 'RING_TIMES')

        then:
        soon.eventually {
            with(row('bed-1019')) {
                heldVersion == docVersion
                delivery.status == 'NOT_STORED'
                state == 'WRONG'
                repair == 'PHONE'
            }
        }

        and: 'a neighbour on the same firmware gets the phone at once, one on another firmware does not'
        row('bed-1026').repair == 'PHONE'
        row('bed-1012').repair == 'RING_TIMES'

        when:
        repair('bed-1019', 'PHONE')

        then:
        row('bed-1019').state == 'COVERED'
    }

    def "a phone alert is called off when the device comes back with the right time"() {
        given:
        repair('bed-1048', 'PHONE')
        assert row('bed-1048').state == 'COVERED'

        when:
        power('bed-1048', true)

        then:
        soon.eventually { assert row('bed-1048').state == 'RIGHT' }
        ask('GET', '/api/things/bed-1048/events').body*.text.any { it.startsWith('Phone alert called off') }
    }

    def "a phone alert does not outlive the alarm time it was set for"() {
        given:
        repair('bed-1048', 'PHONE')

        when:
        assert alarms('bed-1048', '05:00', row('bed-1048').docVersion).status == 202

        then:
        with(row('bed-1048')) {
            state == 'WRONG'
            repair == 'PHONE'
            rings[0].promised == '05:00'
        }
    }

    def "an unwanted ring cannot be stopped by the phone, only announced"() {
        expect:
        row('bed-1055').rings[0].verdict == 'UNWANTED'
        repair('bed-1055', 'PHONE') == 202
        row('bed-1055').state == 'COVERED'
    }

    def "a lost message is sent again and still arrives once"() {
        given:
        ask('POST', '/api/things/bed-1040/lose-next')

        when:
        repair('bed-1040', 'RESEND')

        then:
        soon.eventually {
            with(row('bed-1040')) {
                state == 'RIGHT'
                delivery.status == 'ARRIVED'
                delivery.attempts == 2
            }
        }
    }

    def "a device that never answers is given up and the phone takes over"() {
        given:
        3.times { ask('POST', '/api/things/bed-1040/lose-next') }

        when:
        repair('bed-1040', 'RESEND')

        then:
        soon.eventually {
            with(row('bed-1040')) {
                delivery.status == 'NO_ANSWER'
                repair == 'PHONE'
            }
        }
    }

    def "a cut cable is noticed through the last will, and a quick replug is not mistaken for it"() {
        when:
        power('bed-1007', false)

        then:
        soon.eventually { assert !row('bed-1007').online }

        when:
        5.times { power('bed-1007', true); power('bed-1007', false) }
        power('bed-1007', true)
        sleep(500)

        then:
        soon.eventually { assert row('bed-1007').online }
    }

    def "two people changing the same alarm: one wins, the other is told"() {
        given:
        def version = row('bed-1007').docVersion
        def pool = Executors.newFixedThreadPool(2)

        when:
        def answers = pool.invokeAll(['05:00', '09:00'].collect { t -> { -> alarms('bed-1007', t, version).status } as Callable })*.get()

        then:
        answers.sort(false) == [202, 409]
        row('bed-1007').docVersion == version + 1

        cleanup:
        pool.shutdown()
    }

    def "repairing everything leaves only the customer nobody can reach"() {
        when:
        soon.eventually {
            ask('POST', '/api/repairs', [evening: SPRING])
            with(night().summary) {
                assert waiting == 0
                assert wrong == 1
            }
        }

        then:
        with(night()) {
            rows.findAll { it.state == 'WRONG' }*.thing == ['bed-1033']
            summary.covered == 4
        }
        ask('POST', '/api/repairs', [evening: SPRING]).body.started == 0
    }

    def "a pasted shadow document is judged by the same rules"() {
        given:
        def alarm = [id: 'a', time: '06:30', days: ['SUNDAY']]
        def body = [evening: SPRING, shadow: [version: 3, state: [desired: [zone: 'America/New_York', alarms: [alarm]],
                reported: [version: 3, firmware: '3.6.2', alarms: [alarm], clock: [offsetMinutes: -300]]]]]

        expect:
        with(ask('POST', '/api/check', body).body) {
            rings == [[words: 'Alarm a rings at 07:30 instead of 06:30.', wrong: true]]
            options*.repair == ['RESEND', 'REISSUE', 'RING_TIMES']
            send.ringAt[0].at == '2027-03-14T10:30:00Z'
        }
    }

    def "bad input gets 422 and a reason: #why"() {
        when:
        def r = ask('POST', '/api/check', body)

        then:
        r.status == 422
        r.body.error.contains(why)

        where:
        body                                                                                      || why
        '{'                                                                                       || 'could not be read'
        '{"evening":"2027-03-13"}'                                                                || 'state.desired'
        '{"evening":"2027-03-13","note":"' + 'x' * 5_000_000 + '"}'                                || 'too long'
        shadow('"zone":"America/New_York","alarms":[null]', '"firmware":"4.2.0","clock":{"tz":"MST7"}') || 'empty'
        '{"evening":"2027-03-13","shadow":{"version":2147483647,"state":{"desired":{"zone":"America/New_York","alarms":[]},"reported":{"version":1,"firmware":"4.2.0","clock":{"tz":"MST7"}}}}}' || 'version'
        '{"evening":"1500-01-01"}'                                                                || '2020 to 2037'
        shadow('"zone":"Mars/Base","alarms":[@]', '"firmware":"4.2.0","clock":{"tz":"MST7"}')     || 'desired.zone'
        shadow('"zone":"America/New_York","alarms":[]', '"firmware":"4.2.0","clock":{"tz":"MST7"}') || '1 to 5'
        shadow('"zone":"America/New_York","alarms":[@,@]', '"firmware":"4.2.0","clock":{"tz":"MST7"}') || 'ids must differ'
        shadow('"zone":"America/New_York","alarms":[@]', '"firmware":"4.2.0","clock":{"tz":"EST5EDT"}') || 'not a TZ string'
        shadow('"zone":"America/New_York","alarms":[@]', '"firmware":"4.2.0"')                    || 'needs a clock'
        shadow('"zone":"America/New_York","alarms":[@]', '"firmware":"new","clock":{"tz":"MST7"}') || 'firmware must look like'
    }

    static String shadow(String desired, String reported) {
        """{"evening":"2027-03-13","shadow":{"state":{"desired":{$desired},"reported":{"version":1,$reported}}}}"""
                .replace('@', '{"id":"a","time":"06:30","days":["SUNDAY"]}')
    }

    def "unknown devices and unreadable requests"() {
        expect:
        ask('POST', '/api/things/nope/power', [on: true]).status == 404
        ask('POST', '/api/things/nope/repair', [evening: SPRING, repair: 'RESEND', version: 1]).status == 404
        ask('POST', '/api/things/bed-1012/repair', [evening: SPRING, repair: 'RESEND', version: 7]).status == 409
        ask('POST', '/api/things/bed-1012/repair', [evening: SPRING, repair: 'WISH', version: 7]).status == 422
        ask('GET', '/api/night?evening=soon').status == 422
        ask('POST', '/api/things/bed-1012/power', [:]).status == 422
        ask('GET', '/api/things/nope/events').status == 404
    }
}
