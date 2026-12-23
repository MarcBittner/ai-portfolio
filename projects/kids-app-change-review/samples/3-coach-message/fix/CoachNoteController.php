<?php

namespace Kids\Classroom;

final class CoachNoteController
{
    #[Route('/classrooms/{id}/notes', methods: ['POST'])]
    public function send(Request $request, Classroom $classroom): Response
    {
        $this->denyAccessUnlessGranted('COACH', $classroom);
        $student = $classroom->student($request->request->getInt('student'));
        $this->consent->requireParentConsent($student, 'coach_notes');
        $note = $this->moderation->screen($request->request->getString('message'));

        $this->notes->deliver($classroom, $student->id(), $note);

        return new Response(status: 204);
    }
}
