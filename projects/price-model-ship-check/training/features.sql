-- The inputs of both versions. Every column after price is known when the car is listed.
-- A car that sells again on or after the cut is left out before the cut, so it stays on one side.
SELECT sale_id, car_key, sold_on, seller, price, trim,
       kind, model_line, age_years, miles, grade, drive, region, seller_type, warning_lights,
       (damage_notes LIKE '%dent%' OR damage_notes LIKE '%scratch%') AS body_damage,
       (damage_notes LIKE '%engine%' OR damage_notes LIKE '%leak%' OR damage_notes LIKE '%transmission%')
           AS mechanical_damage,
       (damage_notes LIKE '%frame%') AS frame_damage
FROM sales
WHERE sold_on >= :since AND sold_on < :until
  AND car_key NOT IN (SELECT car_key FROM sales WHERE sold_on >= :held_from)
ORDER BY sale_id
