<?php

namespace Kids\Classroom;

final class LeaderboardController
{
    #[Route('/classrooms/{id}/leaderboard')]
    public function show(Classroom $classroom): JsonResponse
    {
        $this->denyAccessUnlessGranted('MEMBER', $classroom);

        $rows = [];
        foreach ($classroom->students() as $student) {
            $rows[] = [
                'display_name' => $student->displayName(),
                'last_name' => $student->lastName(),
                'email' => $student->email(),
                'birth_date' => $student->birthDate(),
                'puzzles_solved' => $student->puzzlesSolved(),
            ];
        }

        return new JsonResponse($rows);
    }
}
