<form class="search" role="search" method="get" action="<?php echo esc_url( home_url( '/' ) ); ?>">
	<input type="search" name="s" value="<?php echo esc_attr( get_search_query( false ) ); ?>" placeholder="Search" aria-label="Search">
	<button class="button" type="submit">Search</button>
</form>
