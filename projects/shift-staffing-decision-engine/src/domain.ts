export const UNIT_IDS = ["icu", "stepdown", "tele", "medsurg", "ed"] as const;
export type UnitId = (typeof UNIT_IDS)[number];

export interface Unit {
  id: UnitId;
  name: string;
  /** patients per nurse */
  ratio: number;
  census: number;
  oneToOne: number;
}

export interface Nurse {
  id: string;
  name: string;
  home: UnitId;
  skills: UnitId[];
  status: "on_shift" | "off" | "called_out";
  hoursThisWeek: number;
  restHours: number;
  floatsThisMonth: number;
  floatedLastShift: boolean;
  orienting: boolean;
  hourly: number;
  /** set once an accepted decision moved this nurse or brought them in */
  placedAt?: UnitId;
}

export interface Shift {
  label: string;
  units: Unit[];
  nurses: Nurse[];
}

const unit = (id: UnitId, name: string, ratio: number, census: number, oneToOne = 0): Unit => ({
  id, name, ratio, census, oneToOne,
});

type Extra = Partial<Omit<Nurse, "id" | "name" | "home" | "skills">>;
const nurse = (name: string, home: UnitId, skills: UnitId[], extra: Extra = {}): Nurse => ({
  id: name.toLowerCase().replace(/[^a-z]+/g, "-"),
  name, home, skills: [home, ...skills],
  status: "on_shift", hoursThisWeek: 24, restHours: 24, floatsThisMonth: 1,
  floatedLastShift: false, orienting: false, hourly: 52,
  ...extra,
});

/** Invented hospital, invented people. */
export function baseShift(): Shift {
  return {
    label: "Tonight, 7 PM to 7 AM",
    units: [
      unit("icu", "Intensive Care", 2, 9, 1),
      unit("stepdown", "Step-Down", 3, 9),
      unit("tele", "Telemetry", 4, 15),
      unit("medsurg", "Med-Surg", 5, 19),
      unit("ed", "Emergency", 4, 18),
    ],
    nurses: [
      nurse("Ana Ruiz", "icu", ["stepdown"], { hourly: 60 }),
      nurse("Ben Okafor", "icu", ["stepdown", "tele"], { hourly: 58 }),
      nurse("Carla Nguyen", "icu", [], { hourly: 61 }),
      nurse("Dana Whit", "icu", ["stepdown"], { hourly: 57 }),
      nurse("Eli Brooks", "icu", [], { hourly: 55 }),

      nurse("Farah Aziz", "stepdown", ["tele", "icu"], { floatsThisMonth: 4, floatedLastShift: true }),
      nurse("Gus Peretti", "stepdown", ["tele"]),
      nurse("Hana Sato", "stepdown", ["tele", "medsurg"]),
      nurse("Ivan Petrov", "stepdown", ["icu"], { floatsThisMonth: 0, hourly: 54 }),
      nurse("Joy Mensah", "stepdown", [], { orienting: true, hourly: 41 }),

      nurse("Kofi Boateng", "tele", ["medsurg", "stepdown"]),
      nurse("Lena Fischer", "tele", ["medsurg"]),
      nurse("Marco Diaz", "tele", ["stepdown", "medsurg"], { floatsThisMonth: 0 }),
      nurse("Nia Carter", "tele", []),
      nurse("Omar Haddad", "tele", ["medsurg"]),

      nurse("Pia Lund", "medsurg", ["tele"]),
      nurse("Quinn Reyes", "medsurg", []),
      nurse("Rosa Vidal", "medsurg", ["tele"], { floatsThisMonth: 0 }),
      nurse("Sam Whitfield", "medsurg", []),

      nurse("Tara Singh", "ed", ["icu", "stepdown"], { hourly: 59 }),
      nurse("Uma Rao", "ed", []),
      nurse("Victor Hale", "ed", ["tele"]),
      nurse("Wen Li", "ed", []),
      nurse("Ximena Cruz", "ed", []),

      nurse("Yusuf Kaya", "icu", ["stepdown"], { status: "off", hoursThisWeek: 24, restHours: 36, hourly: 58 }),
      nurse("Zoe Marsh", "icu", ["stepdown"], { status: "off", hoursThisWeek: 36, restHours: 20, hourly: 62 }),
      nurse("Arlo Finn", "icu", [], { status: "off", hoursThisWeek: 24, restHours: 7, hourly: 54 }),
      nurse("Bea Santos", "stepdown", ["tele"], { status: "off", hoursThisWeek: 52, restHours: 30 }),
      nurse("Cal Dunn", "tele", ["medsurg", "stepdown"], { status: "off", hoursThisWeek: 12, restHours: 60 }),
      nurse("Devi Shah", "ed", ["icu"], { status: "off", hoursThisWeek: 36, restHours: 14, hourly: 60 }),
    ],
  };
}
