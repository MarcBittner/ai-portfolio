<?php
$current = (int) get_the_ID();
$chosen  = asb_request( 'section' );
$terms   = get_terms( array( 'taxonomy' => 'category', 'hide_empty' => true ) );
$known   = wp_list_pluck( $terms, 'slug' );
$own     = get_the_category( $current );
$section = in_array( $chosen, $known, true ) ? $chosen : ( $own ? $own[0]->slug : '' );
$stories = array_map(
	function ( $post ) {
		$cats = get_the_category( $post->ID );
		return array(
			'id'      => $post->ID,
			'section' => $cats ? $cats[0]->slug : '',
			'date'    => $post->post_date,
		);
	},
	get_posts( array( 'numberposts' => 30 ) )
);

echo '<section class="asb-more"><h2>More for you</h2><p class="asb-pick">Reader mostly reads: ';
foreach ( $terms as $term ) {
	printf(
		'<a href="%s"%s>%s</a> ',
		esc_url( add_query_arg( 'section', $term->slug ) . '#more' ),
		$term->slug === $section ? ' aria-current="true"' : '',
		esc_html( $term->name )
	);
}
echo '</p><ul id="more">';
foreach ( asb_rank_stories( $stories, $section, $current ) as $story ) {
	$cats = get_the_category( $story['id'] );
	printf(
		'<li><a href="%s">%s</a> <small>%s</small></li>',
		esc_url( get_permalink( $story['id'] ) ),
		esc_html( get_the_title( $story['id'] ) ),
		esc_html( $cats ? $cats[0]->name : '' )
	);
}
echo '</ul></section>';
