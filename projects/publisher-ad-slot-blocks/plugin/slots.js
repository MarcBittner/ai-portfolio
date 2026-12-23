jQuery( function ( $ ) {
	var config = window.asbConfig;
	var shift = 0;
	var placed = false;
	var supported = window.PerformanceObserver && ( PerformanceObserver.supportedEntryTypes || [] ).indexOf( 'layout-shift' ) > -1;

	function showShift() {
		$( '#asb-cls' )
			.text( supported ? shift.toFixed( 3 ) : 'not measurable in this browser' )
			.attr( 'data-rating', shift <= 0.1 ? 'good' : shift <= 0.25 ? 'fair' : 'poor' );
		if ( placed ) {
			compare();
		}
	}

	// The last reading with and without reserved space, per screen class, so the two can be read side by side.
	function compare() {
		if ( ! supported ) {
			return;
		}
		var key = 'asb-cls-' + device();
		var seen = JSON.parse( window.sessionStorage.getItem( key ) || '{}' );
		seen[ config.reserve ? 'on' : 'off' ] = shift.toFixed( 3 );
		window.sessionStorage.setItem( key, JSON.stringify( seen ) );
		$( '#asb-compare' ).text( 'Space reserved: ' + ( seen.on || 'not loaded yet' ) + ' · not reserved: ' + ( seen.off || 'not loaded yet' ) );
	}
	if ( supported ) {
		new PerformanceObserver( function ( list ) {
			list.getEntries().forEach( function ( entry ) {
				if ( ! entry.hadRecentInput ) {
					shift += entry.value;
				}
			} );
			showShift();
		} ).observe( { type: 'layout-shift', buffered: true } );
	}
	showShift();

	function device() {
		return window.innerWidth >= 1000 ? 'desktop' : window.innerWidth >= 600 ? 'tablet' : 'mobile';
	}

	var result = window.asbAuction.decide( window.asbAuction.BIDDERS, config.timeout, config.floor );
	var winner = result.winner;

	setTimeout( function () {
		$( '.asb-slot' ).each( function () {
			var size = $( this ).data( 'sizes' )[ device() ];
			var wh = size.split( 'x' );
			var creative = $( '<div class="asb-creative"></div>' )
				.css( { width: wh[ 0 ] + 'px', height: wh[ 1 ] + 'px' } )
				.text( winner ? winner.name + ' · $' + winner.cpm.toFixed( 2 ) + ' · ' + size : 'House ad · ' + size );
			$( this ).find( '.asb-box' ).empty().append( creative );
		} );
		var body = $( '#asb-bids tbody' ).empty();
		result.rows.forEach( function ( row ) {
			$( '<tr></tr>' )
				.toggleClass( 'won', row.status === 'won' )
				.append( $( '<td>' ).text( row.name ), $( '<td>' ).text( '$' + row.cpm.toFixed( 2 ) ), $( '<td>' ).text( row.ms + ' ms' ), $( '<td>' ).text( row.status ) )
				.appendTo( body );
		} );
		$( '#asb-waited' ).text( 'Ads placed after ' + result.waited + ' ms.' );
		// Shift entries arrive a frame or two after the insert.
		setTimeout( function () {
			placed = true;
			showShift();
		}, 300 );
	}, result.waited );
} );
