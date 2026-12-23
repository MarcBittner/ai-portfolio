<?php
$timeout = asb_timeout_ms( asb_request( 'timeout' ) );
$floor   = asb_floor( asb_request( 'floor' ) );
$reserve = '0' !== asb_request( 'reserve' );
$picked  = asb_sizes(
	array(
		'mobile'  => asb_request( 'top_mobile' ),
		'tablet'  => asb_request( 'top_tablet' ),
		'desktop' => asb_request( 'top_desktop' ),
	)
);
$labels  = array( 'mobile' => 'Phone size', 'tablet' => 'Tablet size', 'desktop' => 'Desktop size' );
?>
<section class="bench" aria-labelledby="bench-title">
	<h2 id="bench-title">Ad slot bench: does the story jump when the ads arrive?</h2>
	<p class="shift">Layout shift (CLS) on this load: <span class="cls" id="asb-cls" aria-live="polite">…</span> <span id="asb-compare">&nbsp;</span></p>
	<form method="get" action="<?php echo esc_url( get_permalink() ); ?>">
		<input type="hidden" name="p" value="<?php echo (int) get_the_ID(); ?>">
		<input type="hidden" name="reserve" value="0">
		<label class="check"><input type="checkbox" name="reserve" value="1" <?php checked( $reserve ); ?>> Reserve ad space</label>
		<button type="submit">Load ads</button>
		<details>
		<summary>Slot settings</summary>
		<div class="settings">
		<?php foreach ( $labels as $device => $label ) : ?>
			<label><?php echo esc_html( $label ); ?>
				<select name="top_<?php echo esc_attr( $device ); ?>">
					<?php foreach ( ASB_SIZES[ $device ] as $size ) : ?>
						<option <?php selected( $picked[ $device ], $size ); ?>><?php echo esc_html( $size ); ?></option>
					<?php endforeach; ?>
				</select>
			</label>
		<?php endforeach; ?>
		<label>Bidder timeout (ms)<input type="number" name="timeout" min="200" max="2000" step="100" value="<?php echo (int) $timeout; ?>"></label>
		<label>Floor price ($)<input type="number" name="floor" min="0" max="10" step="0.1" value="<?php echo esc_attr( $floor ); ?>"></label>
		</div>
		</details>
	</form>
	<div class="scroll">
		<table id="asb-bids">
			<thead><tr><th>Bidder</th><th>CPM</th><th>Time</th><th>Result</th></tr></thead>
			<tbody>
				<?php for ( $i = 0; $i < 4; $i++ ) : ?>
					<tr><td>Asking bidder…</td><td></td><td></td><td></td></tr>
				<?php endfor; ?>
			</tbody>
		</table>
	</div>
	<p id="asb-waited">&nbsp;</p>
</section>
