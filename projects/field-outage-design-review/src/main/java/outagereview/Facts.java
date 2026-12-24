package outagereview;

/** What the files cannot say: the fleet, the promise to the client, and the numbers from the load test. */
public record Facts(
        int pilotFleet,
        int launchFleet,
        int unreachableMin,
        int databaseDownMin,
        int catchUpMin,
        int otherConnections,
        int batchFixedMs,
        double rowMs,
        double bulkRowMs,
        int rowsPerSec,
        int bulkRowsPerSec,
        String loadTestClass,
        boolean firmwareFrozen) {

    public Facts withFleet(int devices) {
        return new Facts(pilotFleet, devices, unreachableMin, databaseDownMin, catchUpMin, otherConnections,
                batchFixedMs, rowMs, bulkRowMs, rowsPerSec, bulkRowsPerSec, loadTestClass, firmwareFrozen);
    }

    public Facts withUnreachable(int minutes) {
        return new Facts(pilotFleet, launchFleet, minutes, databaseDownMin, catchUpMin, otherConnections,
                batchFixedMs, rowMs, bulkRowMs, rowsPerSec, bulkRowsPerSec, loadTestClass, firmwareFrozen);
    }

    /** Refuses values the simulation is not made for, by the name the screen shows. */
    public void check() {
        range("Launch fleet", launchFleet, 1, 1_000_000);
        range("Pilot fleet", pilotFleet, 1, 1_000_000);
        if (launchFleet < pilotFleet) {
            throw new IllegalArgumentException("Launch fleet is " + Text.count(launchFleet) + ", smaller than the pilot fleet of "
                    + Text.count(pilotFleet) + ". The pilot fleet is under \"Pilot and load test numbers\".");
        }
        range("Cloud unreachable, minutes", unreachableMin, 1, 240);
        range("Database down, minutes", databaseDownMin, 1, 240);
        range("Caught up within, minutes", catchUpMin, 1, 240);
        range("Connections used by others", otherConnections, 0, 5000);
        range("Fixed time per batch, ms", batchFixedMs, 1, 60_000);
        range("Time per row, one by one, ms", rowMs, 0, 1000);
        range("Time per row, bulk, ms", bulkRowMs, 0, 1000);
        range("Rows per second, one by one", rowsPerSec, 1, 1_000_000);
        range("Rows per second, bulk", bulkRowsPerSec, 1, 1_000_000);
        if (loadTestClass == null || DbClass.of(loadTestClass).isEmpty()) {
            throw new IllegalArgumentException("Load test ran on: \"" + loadTestClass + "\" is not a database class this review knows.");
        }
    }

    private static void range(String name, double value, double min, double max) {
        if (!(value >= min && value <= max)) {
            throw new IllegalArgumentException(String.format(java.util.Locale.ROOT,
                    "%s must be from %,.0f to %,.0f.", name, min, max));
        }
    }
}
