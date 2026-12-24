<?php

namespace App\Bench;

/** An Error, not an Exception: a job that catches exceptions must not survive its own death. */
final class WorkerKilled extends \Error {}
