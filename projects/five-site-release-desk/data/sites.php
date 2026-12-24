<?php
// Invented sample content for the five sites.
return array(
	'main' => array(
		'name' => 'Main site',
		'hero' => array(
			'headline' => 'Run the whole business in one system',
			'text' => 'Finance, distribution and projects for growing companies.',
			'image' => 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIzMjAiIGhlaWdodD0iOTAiPjxyZWN0IHdpZHRoPSIzMjAiIGhlaWdodD0iOTAiIGZpbGw9IiMxZjRlNzkiLz48cGF0aCBkPSJNMjAgNzAgTDkwIDMwIEwxNTAgNTUgTDIzMCAxOCBMMzAwIDQwIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjUiIGZpbGw9Im5vbmUiLz48L3N2Zz4=',
			'image_alt' => 'Revenue chart trending up',
			'cta' => array(
				'label' => 'See a demo',
				'url' => '/demo',
			),
		),
		'form' => array(
			'title' => 'Request a demo',
			'fields' => array( array(
				'name' => 'email',
				'label' => 'Work email',
			), array(
				'name' => 'last_name',
				'label' => 'Last name',
			) ),
			'sample' => array(
				'email' => 'pat@example.com',
				'last_name' => 'Rivera',
			),
		),
		'size_answer' => '51-200 employees',
		'pages' => array( '/', '/demo', '/pricing', '/apps', '/solutions' ),
		'redirects' => array(
			'/request-demo' => '/demo',
		),
		'packages' => array( 'timber/timber', 'demo/seo-tools', 'demo/crm-forms' ),
	),
	'marketplace' => array(
		'name' => 'Marketplace',
		'hero' => array(
			'headline' => 'Add-ons for your ERP',
			'text' => 'Connectors and industry tools built by partners.',
			'image' => 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIzMjAiIGhlaWdodD0iOTAiPjxyZWN0IHdpZHRoPSIzMjAiIGhlaWdodD0iOTAiIGZpbGw9IiM1YjNhOGMiLz48cGF0aCBkPSJNMjAgNzAgTDkwIDMwIEwxNTAgNTUgTDIzMCAxOCBMMzAwIDQwIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjUiIGZpbGw9Im5vbmUiLz48L3N2Zz4=',
			'image_alt' => 'Grid of add-on tiles',
			'cta' => array(
				'label' => 'Browse add-ons',
				'url' => '/apps',
			),
		),
		'form' => array(
			'title' => 'Ask about an add-on',
			'fields' => array( array(
				'name' => 'email',
				'label' => 'Work email',
			), array(
				'name' => 'last_name',
				'label' => 'Last name',
			) ),
			'sample' => array(
				'email' => 'pat@example.com',
				'last_name' => 'Rivera',
			),
		),
		'size_answer' => '51-200',
		'pages' => array( '/', '/apps', '/publish' ),
		'redirects' => array(
			'/marketplace' => '/apps',
			'/integrations' => '/apps',
		),
		'packages' => array( 'timber/timber', 'demo/seo-tools', 'demo/crm-forms' ),
	),
	'community' => array(
		'name' => 'Community',
		'hero' => array(
			'headline' => 'Ask people who run it',
			'text' => 'Forums, release notes and user groups.',
			'image' => 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIzMjAiIGhlaWdodD0iOTAiPjxyZWN0IHdpZHRoPSIzMjAiIGhlaWdodD0iOTAiIGZpbGw9IiMxZDZiNTIiLz48cGF0aCBkPSJNMjAgNzAgTDkwIDMwIEwxNTAgNTUgTDIzMCAxOCBMMzAwIDQwIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjUiIGZpbGw9Im5vbmUiLz48L3N2Zz4=',
			'image_alt' => '',
			'cta' => array(
				'label' => 'Join',
				'url' => '/join',
			),
		),
		'form' => array(
			'title' => 'Join a user group',
			'fields' => array( array(
				'name' => 'email',
				'label' => 'Work email',
			), array(
				'name' => 'last_name',
				'label' => 'Last name',
			) ),
			'sample' => array(
				'email' => 'pat@example.com',
				'last_name' => 'Rivera',
			),
		),
		'size_answer' => '11-50',
		'pages' => array( '/', '/join', '/forums' ),
		'redirects' => array(),
		'packages' => array( 'timber/timber', 'demo/seo-tools', 'demo/crm-forms' ),
	),
	'partners' => array(
		'name' => 'Partner site',
		'hero' => array(
			'headline' => 'Sell and implement with us',
			'text' => 'Training, deal registration and co-marketing.',
			'image' => 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIzMjAiIGhlaWdodD0iOTAiPjxyZWN0IHdpZHRoPSIzMjAiIGhlaWdodD0iOTAiIGZpbGw9IiM4YTRiMTIiLz48cGF0aCBkPSJNMjAgNzAgTDkwIDMwIEwxNTAgNTUgTDIzMCAxOCBMMzAwIDQwIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjUiIGZpbGw9Im5vbmUiLz48L3N2Zz4=',
			'image_alt' => '',
			'cta' => array(
				'label' => 'Apply',
				'url' => '/apply',
			),
		),
		'form' => array(
			'title' => 'Become a partner',
			'fields' => array( array(
				'name' => 'email',
				'label' => 'Work email',
			), array(
				'name' => 'last_name',
				'label' => 'Last name',
			) ),
			'sample' => array(
				'email' => 'pat@example.com',
				'last_name' => 'Rivera',
			),
		),
		'size_answer' => '201+',
		'pages' => array( '/', '/apply', '/training', '/apps' ),
		'redirects' => array(
			'/become-a-partner' => '/apply',
		),
		'packages' => array( 'timber/timber', 'demo/seo-tools', 'demo/crm-forms' ),
	),
	'events' => array(
		'name' => 'Events site',
		'hero' => array(
			'headline' => 'Annual user summit',
			'text' => 'Three days of sessions and hands-on labs.',
			'image' => 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIzMjAiIGhlaWdodD0iOTAiPjxyZWN0IHdpZHRoPSIzMjAiIGhlaWdodD0iOTAiIGZpbGw9IiM4YzJmNGEiLz48cGF0aCBkPSJNMjAgNzAgTDkwIDMwIEwxNTAgNTUgTDIzMCAxOCBMMzAwIDQwIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjUiIGZpbGw9Im5vbmUiLz48L3N2Zz4=',
			'image_alt' => 'Attendees in a lab session',
		),
		'form' => array(
			'title' => 'Save my seat',
			'fields' => array( array(
				'name' => 'email',
				'label' => 'Work email',
			), array(
				'name' => 'last_name',
				'label' => 'Last name',
			) ),
			'sample' => array(
				'email' => 'pat@example.com',
				'last_name' => 'Rivera',
			),
		),
		'size_answer' => '1-10',
		'pages' => array( '/', '/agenda', '/venue' ),
		'redirects' => array(),
		'packages' => array( 'timber/timber', 'demo/seo-tools' ),
	),
);
