<?php
// Loaded by router.php before upload.php, so the page itself stays ordinary.
register_shutdown_function(function () {
    $fatal = error_get_last();
    file_put_contents('/out/probe.json', json_encode([
        'post_empty' => empty($_POST),
        'files_empty' => empty($_FILES),
        'upload_error' => $_FILES['video']['error'] ?? null,
        'fatal' => $fatal && $fatal['type'] === E_ERROR ? strtok($fatal['message'], "\n") : null,
        'php' => PHP_VERSION,
    ]));
});
