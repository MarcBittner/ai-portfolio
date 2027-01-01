-- The word the medical staff released last. A new release takes the place of the old one.
SELECT word, released_at, file, received FROM claim_release WHERE player = :player
ORDER BY released_at DESC LIMIT 1;
