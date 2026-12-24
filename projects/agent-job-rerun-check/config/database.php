<?php

// Only the real runs of the sample jobs use a database, and each run gets an empty one.
return [
    'default' => 'bench',
    'connections' => ['bench' => ['driver' => 'sqlite', 'database' => ':memory:', 'prefix' => '', 'foreign_key_constraints' => true]],
];
