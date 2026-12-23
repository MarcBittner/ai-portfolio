<?php
/**
 * Plugin Name: Search Gate
 * Description: Checks a redesigned site for search and AI crawler faults before it goes live.
 * Version: 1.0.0
 * Requires PHP: 8.1
 */

defined('ABSPATH') || exit;

require __DIR__ . '/rules.php';
require __DIR__ . '/data.php';
require __DIR__ . '/audit.php';
require __DIR__ . '/front.php';
require __DIR__ . '/api.php';
require __DIR__ . '/blocks.php';

register_activation_hook(__FILE__, 'gate_seed');
