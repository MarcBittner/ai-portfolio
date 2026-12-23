<?php
require __DIR__ . '/../plugin/src/slots.php';
require __DIR__ . '/../plugin/src/stories.php';

function check( bool $ok, string $what ): void {
	if ( ! $ok ) {
		fwrite( STDERR, "FAIL: $what\n" );
		exit( 1 );
	}
	echo "ok - $what\n";
}

check( asb_sizes( array() ) === ASB_DEFAULT_SIZES, 'missing sizes fall back to the defaults' );
check( '320x50' === asb_sizes( array( 'mobile' => '320x50' ) )['mobile'], 'an allowed size is kept' );
check( '300x250' === asb_sizes( array( 'mobile' => '1px}body{display:none' ) )['mobile'], 'CSS injection in a size is refused' );
check( '970x250' === asb_sizes( array( 'desktop' => array( 'x' ) ) )['desktop'], 'a non-string size is refused' );
check( 'top-script-x' === asb_slot_id( 'Top"><script>x' ), 'slot names are reduced to a safe id' );
check( 'slot' === asb_slot_id( null ), 'an empty name still gets an id' );
check( 2000 === asb_timeout_ms( '999999' ) && 200 === asb_timeout_ms( '-5' ) && 800 === asb_timeout_ms( 'abc' ), 'timeout is bounded' );
check( 10.0 === asb_floor( '99' ) && 1.0 === asb_floor( null ), 'floor is bounded' );
$css = asb_reserve_css( 'top', ASB_DEFAULT_SIZES );
check( str_contains( $css, '#asb-top .asb-box{min-height:250px;max-width:300px}' ), 'phone height is reserved' );
check( str_contains( $css, '@media (min-width:600px){#asb-top .asb-box{min-height:90px;max-width:728px}}' ), 'tablet height is reserved' );
check( str_contains( $css, '@media (min-width:1000px)' ), 'desktop breakpoint is present' );

$stories = array(
	array( 'id' => 1, 'section' => 'sport', 'date' => '2026-01-03' ),
	array( 'id' => 2, 'section' => 'business', 'date' => '2026-01-04' ),
	array( 'id' => 3, 'section' => 'sport', 'date' => '2026-01-01' ),
	array( 'id' => 4, 'section' => 'sport', 'date' => '2026-01-02' ),
);
check( array( 4, 3, 2 ) === array_column( asb_rank_stories( $stories, 'sport', 1 ), 'id' ), 'own section first, current story left out' );
check( array( 2, 1, 4 ) === array_column( asb_rank_stories( $stories, '', 0 ), 'id' ), 'no section means newest first' );
