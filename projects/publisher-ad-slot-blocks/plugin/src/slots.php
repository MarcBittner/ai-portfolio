<?php
/** Pure slot rules: no WordPress calls, so they are unit tested on plain PHP. */

const ASB_SIZES = array(
	'mobile'  => array( '300x250', '320x50', '320x100', '336x280' ),
	'tablet'  => array( '300x250', '468x60', '728x90' ),
	'desktop' => array( '300x250', '728x90', '970x250', '970x90' ),
);
const ASB_DEFAULT_SIZES = array( 'mobile' => '300x250', 'tablet' => '728x90', 'desktop' => '970x250' );
const ASB_MIN_WIDTH     = array( 'tablet' => 600, 'desktop' => 1000 );

/** Only allow-listed sizes survive, so a request or block attribute can never reach CSS or HTML as free text. */
function asb_sizes( array $input ): array {
	$out = array();
	foreach ( ASB_SIZES as $device => $allowed ) {
		$value          = $input[ $device ] ?? null;
		$out[ $device ] = in_array( $value, $allowed, true ) ? $value : ASB_DEFAULT_SIZES[ $device ];
	}
	return $out;
}

function asb_slot_id( $name ): string {
	$id = trim( preg_replace( '/[^a-z0-9-]+/', '-', strtolower( is_string( $name ) ? $name : '' ) ), '-' );
	return '' === $id ? 'slot' : substr( $id, 0, 40 );
}

function asb_timeout_ms( $value ): int {
	return is_numeric( $value ) ? max( 200, min( 2000, (int) $value ) ) : 800;
}

function asb_floor( $value ): float {
	return is_numeric( $value ) ? round( max( 0.0, min( 10.0, (float) $value ) ), 2 ) : 1.0;
}

function asb_size_parts( string $size ): array {
	return array_map( 'intval', explode( 'x', $size ) );
}

/** CSS that holds each slot's height at every breakpoint before any ad arrives. */
function asb_reserve_css( string $id, array $sizes ): string {
	$selector = '#asb-' . $id . ' .asb-box';
	$css      = '';
	foreach ( asb_sizes( $sizes ) as $device => $size ) {
		list( $width, $height ) = asb_size_parts( $size );
		$rule                   = "$selector{min-height:{$height}px;max-width:{$width}px}";
		$css                   .= isset( ASB_MIN_WIDTH[ $device ] )
			? '@media (min-width:' . ASB_MIN_WIDTH[ $device ] . "px){{$rule}}"
			: $rule;
	}
	return $css;
}
