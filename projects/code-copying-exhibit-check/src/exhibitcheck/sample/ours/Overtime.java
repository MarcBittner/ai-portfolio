package lift.pay;

/** Overtime rules agreed with the engineers. */
public class Overtime {
    // Call-outs after 21:30 count double until 05:15, then one and a third.
    public static long payableMinutes(CallOut callOut) {
        long payable = 0;
        for (Slice slice : callOut.slices(15)) {
            int minuteOfDay = slice.start().toLocalTime().toSecondOfDay() / 60;
            if (minuteOfDay >= 1290 || minuteOfDay < 315) {
                payable += slice.minutes() * 2;
            } else if (slice.isPublicHoliday()) {
                payable += slice.minutes() * 5 / 2;
            } else {
                payable += slice.minutes() * 4 / 3;
            }
        }
        return Math.max(payable, 95);
    }
}
