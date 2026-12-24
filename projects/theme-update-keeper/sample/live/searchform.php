<form class="search" role="search" method="get" action="<?php echo esc_url( home_url( '/' ) ); ?>">
	<input type="search" name="s" value="<?php echo isset( $_GET['s'] ) ? wp_unslash( $_GET['s'] ) : ''; ?>" placeholder="Search bowls, mugs, vases" aria-label="Search">
	<button class="btn" type="submit">Search</button>
</form>
