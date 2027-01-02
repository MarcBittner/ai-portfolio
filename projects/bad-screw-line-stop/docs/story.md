# User story: one screw is not right

**As a** worker at station 3,
**I want** to know at once what I may do when the tool says a screw is not right,
**so that** a sound unit does not stand still and a bad one does not move on.

## Acceptance checks

| Given | When | Then | Test |
|---|---|---|---|
| The rule is "stop at once" and unit 0412 is at station 3 | I record 6.1 and 22 degrees | The reading is written and the unit is held | `A_bad_reading_under_A_writes_the_reading_and_the_hold` |
| The rule is "same screw again" | The second try reads 10.1 and 25 degrees more | The unit goes on, with 47 degrees in all | `Unit_0412_under_B_goes_on_with_47_degrees` |
| A screw is tight enough but turned too little | It is judged | It does not pass | `A_crooked_screw_with_the_right_tightness_stops` |
| The unit is held and my screen was opened before | I press "step done" | Nothing is written and I see why | `A_late_press_from_an_old_screen_is_refused` |
| I recorded the bad reading | I try to release the unit | It stays held until a supervisor releases it | `The_worker_cannot_release_the_own_stop_and_a_supervisor_can` |
| The unit is held | The repair reading is out of limits | Nothing is released | `A_repair_out_of_limits_releases_nothing` |

## Storyboard

| 1. Reading | 2. Stop | 3. Released |
|---|---|---|
| ![The bad reading and the three ways](story-reading.png) | ![Station 3 closed, units behind waiting](story-stop.png) | ![The unit at station 4](story-released.png) |

## Questions for the workshop with the line

1. Who may release a held unit on the night shift?
2. What happens to units that are already past the station?
3. How long may a stop last before somebody else is called?
