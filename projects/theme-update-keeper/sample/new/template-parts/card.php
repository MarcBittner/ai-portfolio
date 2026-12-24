<article class="card">
	<h2 class="card-title"><?php the_title(); ?></h2>
	<?php do_action( 'harbor_after_card_title' ); ?>
	<p class="price"><?php echo esc_html( get_post_meta( get_the_ID(), 'price', true ) ); ?></p>
	<a class="button" href="#"><?php esc_html_e( 'Add to basket', 'harbor' ); ?></a>
</article>
