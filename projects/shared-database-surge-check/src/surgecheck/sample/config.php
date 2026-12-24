<?php
unset($CFG);
global $CFG;
$CFG = new stdClass();

$CFG->dbtype    = 'pgsql';
$CFG->dblibrary = 'native';
$CFG->dbhost    = getenv('DB_HOST');
$CFG->dbname    = getenv('DB_NAME');
$CFG->prefix    = 'lms_';
$CFG->dboptions = [
    'dbpersist'        => false,
    'dbhandlesoptions' => true,
    'fetchbuffersize'  => 100000,
];

$CFG->session_handler_class = '\core\session\redis';
$CFG->lock_factory = '\core\lock\postgres_lock_factory';

require_once(__DIR__ . '/lib/setup.php');
