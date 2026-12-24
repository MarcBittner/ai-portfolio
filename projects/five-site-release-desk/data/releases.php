<?php
// Invented change requests, CRM schema and lock file.
$lock = array(
	'timber/timber'    => array( 'version' => '2.3.2', 'require' => array( 'twig/twig' => '^3.19' ) ),
	'twig/twig'        => array( 'version' => '3.21.1', 'require' => array() ),
	'demo/seo-tools'   => array( 'version' => '4.6.0', 'require' => array() ),
	'demo/crm-forms'   => array( 'version' => '1.8.0', 'require' => array( 'demo/seo-tools' => '^4.2' ) ),
);
$sizes = array( '1-10' => 'small', '11-50' => 'small', '51-200' => 'mid', '201+' => 'large' );
$move  = array(
	'marketplace' => array( '/apps' => '/marketplace' ),
	'main'        => array( '/apps' => '/marketplace' ),
	'partners'    => array( '/apps' => '/marketplace' ),
);
$pages = array(
	'marketplace' => array( '/marketplace' ),
	'main'        => array( '/marketplace' ),
	'partners'    => array( '/marketplace' ),
);

return array(
	'lock'       => $lock,
	'crm_map'    => array(
		'email'     => array( 'to' => 'email' ),
		'last_name' => array( 'to' => 'lastname' ),
	),
	'crm_schema' => array(
		'email'    => array(),
		'lastname' => array(),
	),
	'changes'    => array(
		'hero'     => array(
			'team'      => 'Design',
			'title'     => 'New hero with image and button',
			'summary'   => 'Every site gets the new hero component.',
			'templates' => array( 'hero' ),
			'fix'       => 'Fall back to the headline for alt text, and draw the button only where a site has one.',
			'purge'     => array( '/' ),
			'steps'     => array( 'Merge to the staging branch', 'composer install from the lock file', 'Walk the five staging home pages', 'Promote the same commit to production' ),
		),
		'form'     => array(
			'team'      => 'Marketing',
			'title'     => 'Ask for company size on lead forms',
			'summary'   => 'A new form field, sent to the CRM as company_size_band.',
			'file'      => 'CRM field map',
			'before'    => "email -> email\nlast_name -> lastname",
			'candidate' => array(
				'form_field' => array( 'name' => 'company_size', 'label' => 'Company size' ),
				'schema'     => array( 'company_size_band' => array( 'small', 'mid', 'large' ) ),
				'map'        => array( 'company_size' => array( 'to' => 'company_size_band', 'values' => $sizes ) ),
				'map_skips'  => array( 'events', 'community' ),
			),
			'fixed'     => array(
				'form_field' => array( 'name' => 'company_size', 'label' => 'Company size' ),
				'schema'     => array( 'company_size_band' => array( 'small', 'mid', 'large' ) ),
				'map'        => array( 'company_size' => array( 'to' => 'company_size_band', 'values' => $sizes + array( '51-200 employees' => 'mid' ) ) ),
			),
			'fix'       => 'Map the field on all five sites and translate each form answer to a value the CRM accepts.',
			'purge'     => array( '/', '/demo', '/join', '/apply' ),
			'steps'     => array( 'Add the CRM property', 'Release the field map', 'Release the form template', 'Send one test lead per site' ),
		),
		'redirect' => array(
			'team'      => 'Marketplace',
			'title'     => 'Move /apps to /marketplace',
			'summary'   => 'New address for the add-on catalog on three sites.',
			'file'      => 'redirect rules',
			'before'    => "/marketplace -> /apps   (marketplace site)\n/integrations -> /apps  (marketplace site)",
			'candidate' => array(
				'redirects' => $move,
				'pages'     => $pages,
			),
			'fixed'     => array(
				'remove_redirects' => array( '/marketplace', '/integrations' ),
				'redirects'        => array_merge_recursive( $move, array( 'marketplace' => array( '/integrations' => '/marketplace' ) ) ),
				'pages'            => $pages,
			),
			'fix'       => 'Delete the old reverse rule and point every old address straight at the new one.',
			'purge'     => array( '/', '/apps', '/marketplace' ),
			'steps'     => array( 'Publish the new pages', 'Release the redirect rules', 'Request each old address and expect one 301', 'Resubmit the sitemaps' ),
		),
		'composer' => array(
			'team'      => 'Engineering',
			'title'     => 'Monthly plugin update',
			'summary'   => 'composer update moves the SEO plugin to a new major version.',
			'file'      => 'composer.lock',
			'before'    => "demo/seo-tools 4.6.0\ndemo/crm-forms 1.8.0 (requires demo/seo-tools ^4.2)",
			'candidate' => array( 'lock' => array( 'demo/seo-tools' => array( 'version' => '5.0.0', 'require' => array() ) ) ),
			'fixed'     => array( 'lock' => array( 'demo/seo-tools' => array( 'version' => '4.7.3', 'require' => array() ) ) ),
			'fix'       => 'Stay on the 4.x line until the forms plugin supports 5.',
			'purge'     => array(),
			'steps'     => array( 'Commit composer.json and composer.lock', 'composer install on staging', 'Smoke test forms and page titles', 'composer install the same lock on production' ),
		),
	),
);
