<form class="search" role="search" method="get" action="<?php echo esc_url( home_url( '/' ) ); ?>">
	<input type="search" name="s" value="<?php echo isset( $_GET['s'] ) ? wp_unslash( $_GET['s'] ) : ''; ?>" placeholder="Search" aria-label="Search">
	<button class="btn" type="submit">Search</button>
</form>
