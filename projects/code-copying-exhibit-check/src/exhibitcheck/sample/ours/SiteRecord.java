package lift.model;

/** A building with lifts. */
public class SiteRecord {
    private String name;
    private String street;
    private int lifts;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getStreet() {
        return street;
    }

    public void setStreet(String street) {
        this.street = street;
    }

    public int getLifts() {
        return lifts;
    }
}
