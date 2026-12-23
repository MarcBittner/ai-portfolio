<?php

namespace Kids\Classroom;

final class CoachNoteController
{
    #[Route('/classrooms/{id}/notes', methods: ['POST'])]
    public function send(Request $request, Classroom $classroom): Response
    {
        $note = $request->request->getString('message');

        $this->notes->deliver($classroom, $request->request->getInt('student'), $note);

        return new Response(status: 204);
    }
}
