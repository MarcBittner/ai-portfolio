# Five worked examples

Each result follows from the formulas below. `tests/test_strength.py` checks the program against each result, within 1 %.

## Where the numbers come from

| Value | Rule |
|---|---|
| Light loading, 3,000 ft or lower: 8 lb/sq ft on round surfaces, 13 on flat, no ice | [Rule 43.2](https://ia.cpuc.ca.gov/gos/go95/go_95_rule_43_2.html) |
| Heavy loading, above 3,000 ft: 6 lb/sq ft on round surfaces, 10 on flat, 0.5 in of ice on wires | [Rule 43.1](https://ia.cpuc.ca.gov/gos/go95/go_95_rule_43_1.html) |
| Safety factor for wood poles: 4 (grade A), 3 (B), 2 (C) | [Table 4](https://ia.cpuc.ca.gov/gos/go95/go_95_table_4.html) |
| Replace or reinforce before the factor falls below 2/3 of that in grades A and B, 1/2 in grade C, never below 1 | [Rule 44.3](https://ia.cpuc.ca.gov/gos/go95/go_95_rule_44_3.html) |
| Fibre strength: Douglas fir and southern pine 8,000 lb/sq in, western red cedar 6,000 | [Table 5](https://ia.cpuc.ca.gov/gos/go95/go_95_table_5.html) |

The values were read on these pages on 2026-12-24. Check them against the current rule before using the tool on real poles.

So the replacement limits are 2.667 (A), 2.000 (B) and 1.000 (C).

## Formulas

- Setting depth = 10 % of the length + 2 ft. Height out of the ground H = length - depth.
- Wind on wires = pressure x diameter / 12 x average of both spans x number x height.
- Wind on the pole = pressure x H² x (Dg + 2 Dt) / 72, with the ground and top diameters in inches. This is the moment of a straight taper.
- Pull of an angle = 2 x tension x sin(angle / 2) x number x height.
- Equipment = pressure x area x height + weight x offset from the pole.
- Wires held off centre = weight per foot x average span x number x offset.
- Ice on a wire of diameter d: the diameter grows by 1 in. The weight grows by 1.244 x 0.5 x (d + 0.5) lb/ft (ice at 57 lb per cubic foot).
- Strength, solid = 0.000264 x fibre strength x C³. C is the circumference in inches.
- Strength, hollow = 0.000264 x fibre strength x (C³ - Ci⁴ / C), with Ci = C - 2 pi x shell. The inner circle is divided by the outer radius, because the fibre that breaks first is on the outside.
- Safety factor = strength / moment.

Top circumference by class: 1: 27, 2: 25, 3: 23, 4: 21, 5: 19, 6: 17, 7: 15 in.

## 1. Solid pole

Douglas fir, 40 ft, class 4, grade B, sea level, C = 33 in. Three wires, 0.72 in, at 33.5 ft. Spans 220 and 240 ft. No angle.

- H = 40 - 6 = 34 ft. Dg = 33 / pi = 10.504 in. Dt = 21 / pi = 6.685 in.
- Wires: 8 x 0.72 / 12 x 230 x 3 x 33.5 = 11,095
- Pole: 8 x 34² x (10.504 + 13.369) / 72 = 3,066
- Moment 14,162 ft-lb. Strength 0.000264 x 8,000 x 35,937 = 75,899 ft-lb.
- **Safety factor 5.360**

## 2. Hollow pole

Western red cedar, 45 ft, class 3, grade C, sea level, C = 40 in, 2.5 in of sound shell. Three wires, 0.6 in, at 38 ft. Spans 200 and 200 ft.

- H = 45 - 6.5 = 38.5 ft. Dg = 12.732 in. Dt = 7.321 in.
- Wires: 8 x 0.6 / 12 x 200 x 3 x 38 = 9,120. Pole: 8 x 38.5² x (12.732 + 14.642) / 72 = 4,508. Moment 13,628 ft-lb.
- Ci = 40 - 15.708 = 24.292 in. Solid strength 101,376. The core takes away 0.000264 x 6,000 x 24.292⁴ / 40 = 13,790. Strength 87,586 ft-lb.
- **Safety factor 6.427**

## 3. Line angle

Southern pine, 45 ft, class 2, grade A, sea level, C = 39.5 in. Three wires, 0.8 in, at 38 ft, tension 2,400 lb. Spans 180 and 220 ft. Angle 6 degrees.

- H = 38.5 ft. Dg = 12.573 in. Dt = 7.958 in.
- Wires: 8 x 0.8 / 12 x 200 x 3 x 38 = 12,160. Pole: 4,692.
- Pull of one wire: 2 x 2,400 x sin 3° = 251.2 lb. Moment 251.2 x 3 x 38 = 28,638.
- Moment 45,490 ft-lb. Strength 130,162 ft-lb.
- **Safety factor 2.861**

## 4. Heavy loading

Douglas fir, 40 ft, class 3, grade B, 4,200 ft up, C = 35 in. Three wires, 0.5 in, 0.25 lb/ft, at 33 ft, held 1.5 ft off centre. Spans 160 and 160 ft. A round transformer: 600 lb, 1.5 ft off the pole, at 27 ft, 6 sq ft.

- H = 34 ft. Dg = 11.141 in. Dt = 7.321 in. Pressure 6.
- Wires with ice, 1.5 in: 6 x 1.5 / 12 x 160 x 3 x 33 = 11,880
- Ice weighs 1.244 x 0.5 x 1.0 = 0.622, so 0.872 lb/ft in all: 418.6 lb x 1.5 ft = 628
- Pole: 6 x 34² x (11.141 + 14.642) / 72 = 2,484
- Transformer: wind 6 x 6 x 27 = 972. Weight 600 x 1.5 = 900.
- Moment 16,864 ft-lb. Strength 90,552 ft-lb.
- **Safety factor 5.370**

## 5. Cables of other companies

Douglas fir, 45 ft, class 4, grade C, sea level, C = 34 in. Three wires, 0.6 in, at 38 ft, 1,800 lb. Two cables, 1.8 in, at 24 ft, 900 lb. Spans 200 and 220 ft. Angle 2 degrees. A flat cabinet: 200 lb, 1 ft off the pole, at 12 ft, 4 sq ft.

- H = 38.5 ft. Dg = 10.823 in. Dt = 6.685 in.
- Wires: 9,576. Cables: 8 x 1.8 / 12 x 210 x 2 x 24 = 12,096. The cables load this pole more than the wires do.
- Angle: 2 x sin 1° = 0.0349. Wires 0.0349 x 1,800 x 3 x 38 = 7,162. Cables 0.0349 x 900 x 2 x 24 = 1,508.
- Pole: 3,984. Cabinet: wind 13 x 4 x 12 = 624, weight 200.
- Moment 35,151 ft-lb. Strength 83,010 ft-lb.
- **Safety factor 2.362**
