package drift

import drift.rule.Merge
import drift.rule.Routine
import spock.lang.Specification

import static drift.Cases.*

/** The phone and the device both changed the alarm while they could not reach each other. */
class MergeSpec extends Specification {

    static final Routine BASE = routine('07:00')

    def "#why"() {
        when:
        def m = Merge.safe(BASE, phone, device, NIGHT)

        then:
        m.result() == result
        m.needsCustomer() == ask

        where:
        why                                          | phone                          | device                         || result                         | ask
        'one side changed the time'                  | routine('06:15')               | BASE                           || routine('06:15')               | false
        'each side changed something else'           | routine('07:00', WORK)         | routine('06:15')               || routine('06:15', WORK)         | false
        'both chose the same time'                   | routine('06:15')               | routine('06:15')               || routine('06:15')               | false
        'two times: the one that rings first'        | routine('06:15')               | routine('07:45')               || routine('06:15')               | true
        'two times: 23:30 tonight is before 06:00'   | routine('06:00')               | routine('23:30')               || routine('23:30')               | true
        'two sets of days: both'                     | routine('07:00', WORK)         | routine('07:00', WEEKEND)      || routine('07:00', DAILY)        | true
        'switched off, nothing else changed'         | BASE                           | routine('07:00', DAILY, LA, false) || routine('07:00', DAILY, LA, false) | false
        'switched off here, new time there: stays on'| routine('06:15')               | routine('07:00', DAILY, LA, false) || routine('06:15')           | true
        'the same with the sides swapped'            | routine('07:00', DAILY, LA, false) | routine('06:15')           || routine('06:15')               | true
        'the zone comes from the phone'              | routine('07:00', DAILY, NY)    | routine('06:15')               || routine('06:15', DAILY, NY)    | false
    }

    static final List WEEKEND = [java.time.DayOfWeek.SATURDAY, java.time.DayOfWeek.SUNDAY]
    static final String NY = 'America/New_York'

    def "every field says where its value came from"() {
        when:
        def m = Merge.safe(BASE, routine('06:15'), routine('07:00', DAILY, LA, false), NIGHT)

        then:
        m.fields()*.name() == ['Alarm', 'Wake time', 'Days']
        m.fields()[0].conflict()
        m.fields()[0].reason().contains('missed')
        m.fields()[1].result() == '06:15'
    }
}
