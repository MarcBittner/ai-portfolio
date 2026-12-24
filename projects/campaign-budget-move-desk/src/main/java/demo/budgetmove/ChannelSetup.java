package demo.budgetmove;

/**
 * What the desk knows about an outside ad system.
 *
 * @param cap daily cap in grosze at the start of the day
 * @param perMinute average demand in grosze a minute, used only by the simulated system
 * @param reportLag minutes until a minute of spend shows up in the reports
 * @param overrunPercent how far this system may bill past the cap it was given
 */
record ChannelSetup(String name, long cap, long perMinute, int reportLag, int overrunPercent) {
    long worstCase(long cap) {
        return cap + cap * overrunPercent / 100;
    }

    /** The largest cap whose worst case stays within the money given. */
    long capWithin(long money) {
        long cap = money * 100 / (100 + overrunPercent);
        while (worstCase(cap + 1) <= money) cap++;
        while (cap > 0 && worstCase(cap) > money) cap--;
        return Math.max(cap, 0);
    }
}
