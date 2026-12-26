export const SCHEMA = [
  `CREATE TABLE IF NOT EXISTS spaces (
     id CHAR(36) CHARACTER SET ascii PRIMARY KEY,
     seen_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
     KEY by_seen (seen_at)
   ) ENGINE=InnoDB`,
  `CREATE TABLE IF NOT EXISTS visits (
     space CHAR(36) CHARACTER SET ascii NOT NULL, id VARCHAR(20) NOT NULL,
     unit VARCHAR(60) NOT NULL, patient VARCHAR(80) NOT NULL, room VARCHAR(10) NOT NULL,
     from_day CHAR(10) NOT NULL, to_day CHAR(10) NOT NULL,
     PRIMARY KEY (space, id),
     FOREIGN KEY (space) REFERENCES spaces (id) ON DELETE CASCADE
   ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4`,
  `CREATE TABLE IF NOT EXISTS caregivers (
     space CHAR(36) CHARACTER SET ascii NOT NULL, id VARCHAR(40) NOT NULL,
     name VARCHAR(80) NOT NULL, goes_by VARCHAR(80) NOT NULL, role VARCHAR(40) NOT NULL,
     PRIMARY KEY (space, id),
     FOREIGN KEY (space) REFERENCES spaces (id) ON DELETE CASCADE
   ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4`,
  `CREATE TABLE IF NOT EXISTS shifts (
     space CHAR(36) CHARACTER SET ascii NOT NULL, visit_id VARCHAR(20) NOT NULL, caregiver_id VARCHAR(40) NOT NULL,
     shift ENUM('day','night') NOT NULL,
     PRIMARY KEY (space, visit_id, caregiver_id, shift),
     FOREIGN KEY (space, visit_id) REFERENCES visits (space, id) ON DELETE CASCADE,
     FOREIGN KEY (space, caregiver_id) REFERENCES caregivers (space, id) ON DELETE CASCADE
   ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4`,
  // one_comment is what makes a phone's retry harmless.
  `CREATE TABLE IF NOT EXISTS comments (
     id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
     space CHAR(36) CHARACTER SET ascii NOT NULL, client_key CHAR(36) CHARACTER SET ascii NOT NULL,
     visit_id VARCHAR(20) NOT NULL, body TEXT NOT NULL, source VARCHAR(80) NOT NULL,
     answer MEDIUMTEXT NOT NULL, rejected MEDIUMTEXT NOT NULL,
     UNIQUE KEY one_comment (space, client_key),
     FOREIGN KEY (space, visit_id) REFERENCES visits (space, id) ON DELETE CASCADE
   ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4`,
  `CREATE TABLE IF NOT EXISTS pieces (
     id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
     space CHAR(36) CHARACTER SET ascii NOT NULL, comment_id BIGINT UNSIGNED NOT NULL,
     status ENUM('sent','open','closed') NOT NULL,
     route ENUM('send','private','hold','manager','safety','none') NOT NULL,
     detail MEDIUMTEXT NOT NULL,
     KEY waiting (space, status, route),
     FOREIGN KEY (space) REFERENCES spaces (id) ON DELETE CASCADE,
     FOREIGN KEY (comment_id) REFERENCES comments (id) ON DELETE CASCADE
   ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4`,
  `CREATE TABLE IF NOT EXISTS recipients (
     piece_id BIGINT UNSIGNED NOT NULL, space CHAR(36) CHARACTER SET ascii NOT NULL, caregiver_id VARCHAR(40) NOT NULL,
     PRIMARY KEY (piece_id, caregiver_id), KEY by_person (space, caregiver_id),
     FOREIGN KEY (piece_id) REFERENCES pieces (id) ON DELETE CASCADE,
     FOREIGN KEY (space, caregiver_id) REFERENCES caregivers (space, id) ON DELETE CASCADE
   ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4`,
  // Rows are only added. entry_no makes two writers of the same balance collide instead of paying twice.
  `CREATE TABLE IF NOT EXISTS ledger (
     id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
     space CHAR(36) CHARACTER SET ascii NOT NULL, visit_id VARCHAR(20) NOT NULL, caregiver_id VARCHAR(40) NOT NULL,
     entry_no INT UNSIGNED NOT NULL, points INT NOT NULL, why VARCHAR(120) NOT NULL,
     UNIQUE KEY one_entry (space, visit_id, caregiver_id, entry_no),
     FOREIGN KEY (space, visit_id) REFERENCES visits (space, id) ON DELETE CASCADE,
     FOREIGN KEY (space, caregiver_id) REFERENCES caregivers (space, id) ON DELETE CASCADE
   ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4`,
];
