<?php

namespace Kids\Classroom;

final class StudentSearch
{
    public function find(int $classroomId, string $name): array
    {
        $sql = 'SELECT id, display_name FROM students WHERE classroom_id = ? AND display_name LIKE ?';

        return $this->db->fetchAllAssociative($sql, [$classroomId, "%{$name}%"]);
    }
}
