<?php
$id    = asb_slot_id( $attributes['name'] ?? '' );
$input = $attributes;
foreach ( array_keys( ASB_SIZES ) as $device ) {
	$override = asb_request( $id . '_' . $device );
	if ( null !== $override ) {
		$input[ $device ] = $override;
	}
}
$sizes   = asb_sizes( $input );
$reserve = '0' !== asb_request( 'reserve' );
if ( $reserve ) {
	printf( '<style>%s</style>', asb_reserve_css( $id, $sizes ) ); // Built only from allow-listed values.
}
printf(
	'<aside id="asb-%1$s" class="asb-slot" data-slot="%1$s" data-sizes="%2$s" aria-label="Advertisement"><span class="asb-label">Advertisement</span><div class="asb-box"></div></aside>',
	esc_attr( $id ),
	esc_attr( wp_json_encode( $sizes ) )
);
