<?php
/* Plugin Name: Bedrock autoloader */
if ( is_blog_installed() && class_exists( \Roots\Bedrock\Autoloader::class ) ) {
	new \Roots\Bedrock\Autoloader();
}
