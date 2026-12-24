<article class="card">
	<h2 class="card-title"><?php the_title(); ?></h2>
	<p class="maker">Thrown by <?php echo esc_html( get_post_meta( get_the_ID(), 'maker', true ) ); ?></p>
	<p class="price"><?php echo esc_html( get_post_meta( get_the_ID(), 'price', true ) ); ?></p>
	<a class="btn" href="#"><?php esc_html_e( 'Add to basket', 'harbor' ); ?></a>
</article>
