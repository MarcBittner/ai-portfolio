package desk;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
class Applicant {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;
    String name;
    int rating;
    boolean formerPow;
    boolean purpleHeart;
    boolean dishonorable;
    int yearsSinceCombat;
    boolean combat;
    int income;
    int dependents;

    protected Applicant() {
    }

    Applicant(String name, Facts f) {
        this.name = name;
        rating = f.rating();
        formerPow = f.formerPow();
        purpleHeart = f.purpleHeart();
        dishonorable = f.dishonorable();
        yearsSinceCombat = f.yearsSinceCombat();
        combat = f.combat();
        income = f.income();
        dependents = f.dependents();
    }

    Facts facts() {
        return new Facts(rating, formerPow, purpleHeart, dishonorable, yearsSinceCombat, combat, income, dependents);
    }
}
