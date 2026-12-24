<?php
require __DIR__ . '/../vendor/autoload.php';
require __DIR__ . '/../web/app/plugins/release-desk/src/Checks.php';
require __DIR__ . '/../web/app/plugins/release-desk/src/Desk.php';

$views = __DIR__ . '/../web/app/themes/five-sites/views/';
$twig  = new Twig\Environment( new Twig\Loader\FilesystemLoader( $views ), array( 'strict_variables' => true ) );
$desk  = new FiveSites\Desk(
	require __DIR__ . '/../data/sites.php',
	require __DIR__ . '/../data/releases.php',
	$views,
	fn( $file, $context ) => $twig->render( $file, $context )
);

function same( $want, $got, string $what ): void {
	if ( $want !== $got ) {
		fwrite( STDERR, "FAIL $what: " . var_export( $got, true ) . "\n" );
		exit( 1 );
	}
}

$broken = fn( $report, $check ) => array_values( array_map( fn( $s ) => $s['slug'], array_filter( $report['sites'], fn( $s ) => (bool) $s['results'][ $check ] ) ) );

foreach (
	array(
		'hero'     => array( 'templates', array( 'community', 'partners', 'events' ) ),
		'form'     => array( 'crm', array( 'main', 'community', 'events' ) ),
		'redirect' => array( 'redirects', array( 'marketplace' ) ),
		'composer' => array( 'dependencies', array( 'main', 'marketplace', 'community', 'partners' ) ),
	) as $id => [ $check, $sites ]
) {
	$before = $desk->check( $id, false );
	same( $sites, $broken( $before, $check ), "$id blocks the expected sites" );
	same( count( $sites ), $before['failed'], "$id fails no other check" );
	same( false, $desk->release( $id, false )['released'], "$id cannot be released" );
	same( 0, $desk->check( $id, true )['failed'], "$id passes once fixed" );
	same( true, $desk->release( $id, true )['released'], "$id releases once fixed" );
}
same( null, $desk->check( 'nope', false ), 'unknown change' );
same( 'Redirect chain of 2 hops: /a -> /b -> /c', FiveSites\Checks::redirects( array( '/a' => '/b', '/b' => '/c' ), array( '/c' ) )[0], 'chain' );
echo "checks pass\n";
