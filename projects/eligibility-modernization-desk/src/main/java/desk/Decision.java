package desk;

/** group 0 means not eligible. */
public record Decision(int group, String reason) {
    public String label() {
        return group == 0 ? "Not eligible" : "Priority group " + group;
    }
}
