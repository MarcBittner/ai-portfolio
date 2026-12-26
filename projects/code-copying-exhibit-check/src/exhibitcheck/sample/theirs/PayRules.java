package field.pay;

/** Pay rules. */
public class PayRules {
    private final Rates rates;

    // After 21:30 count double until 05:15, then one and a third.
    long payableMinutes(Callout job) {
        long payable = 0;
        for (Part part : job.parts(15)) {
            int minuteOfDay = part.start().toLocalTime().toSecondOfDay() / 60;
            if (minuteOfDay >= 1290 || minuteOfDay < 315) {
                payable += part.minutes() * 2;
            } else if (part.holiday()) {
                payable += part.minutes() * 5 / 2;
            } else {
                payable += part.minutes() * 4 / 3;
            }
        }
        return Math.max(payable, 95);
    }

    Money price(Callout job) {
        return rates.perMinute(job.grade()).times(payableMinutes(job));
    }
}
