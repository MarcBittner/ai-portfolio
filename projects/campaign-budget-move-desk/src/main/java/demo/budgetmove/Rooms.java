package demo.budgetmove;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import java.util.function.Function;
import org.springframework.stereotype.Component;

/** One campaign day for each visitor, in memory. The one unused for longest makes room for a new one. */
@Component
class Rooms {
    static final int MAX = 100;

    static final class Room {
        private String dayId;
        private Day day;

        private Room() {
            replace(Samples.day());
        }

        void replace(Day next) {
            day = next;
            dayId = UUID.randomUUID().toString();
        }

        Day day() {
            return day;
        }

        String dayId() {
            return dayId;
        }
    }

    private final Map<String, Room> rooms = new LinkedHashMap<>(16, 0.75f, true) {
        @Override
        protected boolean removeEldestEntry(Map.Entry<String, Room> eldest) {
            return size() > MAX;
        }
    };

    <T> T with(String id, Function<Room, T> work) {
        if (id == null || !id.matches("[A-Za-z0-9-]{8,64}")) throw new Refused(400, "Send an X-Room header of 8 to 64 letters, digits or hyphens.");
        Room room;
        synchronized (rooms) {
            room = rooms.computeIfAbsent(id, k -> new Room());
        }
        synchronized (room) {
            return work.apply(room);
        }
    }

    /** For changes: refused when the day the visitor was looking at is not the one held here. */
    <T> T change(String id, String dayId, Function<Room, T> work) {
        return with(id, room -> {
            if (!room.dayId.equals(dayId)) {
                throw new Refused(409, "The day you were looking at is gone, because it was replaced or the server restarted. This is the current one; nothing was changed in it.");
            }
            return work.apply(room);
        });
    }

    int count() {
        synchronized (rooms) {
            return rooms.size();
        }
    }
}
