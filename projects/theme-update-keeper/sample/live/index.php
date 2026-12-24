<?php get_header(); ?>
<div class="cards">
	<?php
	while ( have_posts() ) :
		the_post();
		get_template_part( 'template-parts/card' );
	endwhile;
	?>
</div>
<?php get_footer(); ?>
