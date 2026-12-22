package portal;

import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

final class Views {
    private Views() {}

    record Summary(long id, String firstName, String lastName, String testName, String stage, String needs) {}

    record Step(String label, boolean done, boolean current) {}

    record PatientView(long id, String firstName, String testName, String clinic, String headline, String detail,
            List<Step> steps, LocalDate expectedFrom, LocalDate expectedTo,
            String action, List<String> slots, String booked) {}

    record EventLine(String eventId, String type, int sampleNo, String outcome, Instant receivedAt) {}

    record MessageLine(String body, boolean sent) {}

    record AccessLine(String actor, String action, Instant at) {}

    record CareView(long id, String patient, String testName, String stage, int sampleNo, String needs,
            List<EventLine> events, List<MessageLine> messages, List<AccessLine> access) {}

    record EventRequest(String eventId, EventType type, Integer sampleNo) {}

    record EventResult(String outcome) {}

    record SlotRequest(String slot) {}
}
