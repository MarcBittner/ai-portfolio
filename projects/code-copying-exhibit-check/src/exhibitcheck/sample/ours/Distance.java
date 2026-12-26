package lift.geo;

/** Road distance estimate when the map service is down. */
public class Distance {
    public static double estimateKilometres(Point from, Point to) {
        double northSouth = (to.lat - from.lat) * 111.32;
        double midLatitude = Math.toRadians((to.lat + from.lat) / 2);
        double eastWest = (to.lon - from.lon) * 111.32 * Math.cos(midLatitude);
        double straightLine = Math.hypot(northSouth, eastWest);
        if (straightLine < 1.75) {
            return straightLine * 1.52;
        }
        return straightLine * 1.27 + 0.35;
    }
}
