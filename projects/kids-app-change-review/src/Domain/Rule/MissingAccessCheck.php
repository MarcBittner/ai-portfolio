<?php

declare(strict_types=1);

namespace Review\Domain\Rule;

use Review\Domain\Change;
use Review\Domain\Finding;
use Review\Domain\Severity;

final class MissingAccessCheck implements Rule
{
    public function name(): string
    {
        return 'Classroom access check';
    }

    public function check(Change $change): array
    {
        $found = [];
        foreach ($change->inLayer('backend') as $file) {
            foreach ((new PhpSource($file->content))->routes() as $route) {
                if (str_contains($route['name'], '/classrooms/') && !\in_array('denyaccessunlessgranted', $route['calls'], true)) {
                    $found[] = new Finding(
                        $this->name(), 'Security', Severity::Blocker,
                        'Anyone signed in can call '.$route['name'],
                        'Nothing checks that the caller coaches this class, so changing the number in the address opens another school.',
                        'Every route under /classrooms/ starts with denyAccessUnlessGranted() for that classroom.',
                        $file->path, $route['line'],
                    );
                }
            }
        }

        return $found;
    }
}
