<?php
/** Personalisation: stories from the reader's section first, newest first, never the one being read. */
function asb_rank_stories( array $stories, string $section, int $current_id, int $limit = 3 ): array {
	$stories = array_filter( $stories, fn( $s ) => $s['id'] !== $current_id );
	usort(
		$stories,
		fn( $a, $b ) => array( $b['section'] === $section, $b['date'] ) <=> array( $a['section'] === $section, $a['date'] )
	);
	return array_slice( $stories, 0, max( 0, $limit ) );
}
