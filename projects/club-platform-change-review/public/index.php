<?php
declare(strict_types=1);

require __DIR__ . '/../vendor/autoload.php';

use Club\App;
use Symfony\Component\HttpFoundation\Request;

(new App())->handle(Request::createFromGlobals())->send();
