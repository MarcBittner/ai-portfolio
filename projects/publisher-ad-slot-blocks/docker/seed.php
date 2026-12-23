<?php
$para = fn( $t ) => "<!-- wp:paragraph --><p>$t</p><!-- /wp:paragraph -->\n";
$slot = fn( $a ) => '<!-- wp:asb/ad-slot ' . wp_json_encode( $a ) . " /-->\n";
$top  = $slot( array( 'name' => 'top' ) );
$mid  = $slot( array( 'name' => 'mid', 'desktop' => '728x90', 'mobile' => '300x250' ) );
$more = "<!-- wp:asb/more-stories /-->\n";

$stories = array(
	array( 'Derby goes to penalties after a late equaliser', 'Sport', 'derby-goes-to-penalties' ),
	array( 'Coach names an unchanged side for Saturday', 'Sport', 'unchanged-side' ),
	array( 'Five weekend walks that end at a good bakery', 'Lifestyle', 'weekend-walks' ),
	array( 'The small kitchen that cooks for two hundred', 'Lifestyle', 'small-kitchen' ),
	array( 'Regional lenders report a quieter quarter', 'Business', 'quieter-quarter' ),
	array( 'What a shorter supplier list saves a small firm', 'Business', 'supplier-list' ),
	array( 'Academy graduate signs a first contract', 'Sport', 'first-contract' ),
);
foreach ( $stories as $i => list( $title, $section, $slug ) ) {
	$term = term_exists( $section, 'category' ) ?: wp_insert_term( $section, 'category' );
	$body = $top
		. $para( 'The ground was still filling when the first chance came, a header that struck the bar and dropped to safety.' )
		. $para( 'Both sides settled after that. The home team kept the ball; the visitors waited and broke quickly down the left.' )
		. $mid
		. $para( 'The equaliser arrived in stoppage time, from a corner nobody wanted to claim, and the stand behind the goal did the rest.' )
		. $para( 'Readers on a phone should be able to follow that sentence without the page moving under their thumb.' )
		. $more;
	wp_insert_post(
		array(
			'post_title'    => $title,
			'post_name'     => $slug,
			'post_content'  => $body,
			'post_excerpt'  => $title . '. An invented story on a demo news site.',
			'post_status'   => 'publish',
			'post_category' => array( (int) $term['term_id'] ),
			'post_date'     => gmdate( 'Y-m-d H:i:s', strtotime( '2026-12-20 12:00' ) - $i * 3600 ),
		),
		true
	);
}
wp_delete_post( 1, true );
