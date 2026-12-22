package dev.loaddesk;

import java.util.List;

/** An invented client program: what the pilot proved and what the launch has to carry. */
public record Program(String id, String name, String client, String measures, int pilotDevices, int launchDevices,
                      int secondsBetweenReadings, String promise) {
    public double launchPerSecond() {
        return (double) launchDevices / secondsBetweenReadings;
    }

    public double pilotPerSecond() {
        return (double) pilotDevices / secondsBetweenReadings;
    }

    static final List<Program> ALL = List.of(
            new Program("bike", "Connected exercise bike", "a fitness hardware maker", "ride cadence and power",
                    400, 120_000, 10, "Every ride total on the rider's screen is right."),
            new Program("purifier", "Air purifier fleet", "a home appliance brand", "particle levels and filter life",
                    600, 250_000, 30, "The filter reminder is sent once, on time."),
            new Program("shredder", "Office shredder fleet", "an office equipment maker", "jams and motor temperature",
                    150, 40_000, 15, "A hot motor reaches the service team."));
}
