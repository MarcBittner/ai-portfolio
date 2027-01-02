<?php

/** One hash over the plugin's files; tests/test_results.py computes the same in Python. */
function fingerprint(string $dir): string
{
    $files = [];
    foreach (new RecursiveIteratorIterator(new RecursiveDirectoryIterator($dir, FilesystemIterator::SKIP_DOTS)) as $file) {
        $files[substr($file->getPathname(), strlen($dir) + 1)] = $file->getPathname();
    }
    ksort($files, SORT_STRING);
    $all = hash_init('sha256');
    foreach ($files as $name => $path) {
        hash_update($all, $name . "\0" . file_get_contents($path) . "\0");
    }
    return hash_final($all);
}
