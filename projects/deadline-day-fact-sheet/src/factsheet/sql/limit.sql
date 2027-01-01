SELECT minutes, released_at, file, received FROM claim_limit WHERE player = :player
ORDER BY released_at DESC LIMIT 1;
