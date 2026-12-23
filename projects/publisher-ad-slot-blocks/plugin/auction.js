/* Header bidding as Prebid runs it: ask every bidder at once, drop late bids, apply the floor, highest wins.
   The bidders here are invented and answer inside the page. */
( function ( root ) {
	var BIDDERS = [
		{ name: 'Northfield Exchange', cpm: 2.4, ms: 260 },
		{ name: 'Harbor Media', cpm: 3.1, ms: 620 },
		{ name: 'Slowpoke Network', cpm: 4.8, ms: 1400 },
		{ name: 'Penny Ads', cpm: 0.6, ms: 180 }
	];

	function decide( bids, timeout, floor ) {
		var rows = bids.map( function ( b ) {
			var status = b.ms > timeout ? 'too late' : b.cpm < floor ? 'below floor' : 'lost';
			return { name: b.name, cpm: b.cpm, ms: b.ms, status: status };
		} );
		var winner = rows.filter( function ( r ) { return r.status === 'lost'; } )
			.sort( function ( a, b ) { return b.cpm - a.cpm; } )[ 0 ] || null;
		if ( winner ) {
			winner.status = 'won';
		}
		var waited = Math.min( timeout, Math.max.apply( null, bids.map( function ( b ) { return b.ms; } ) ) );
		return { rows: rows, winner: winner, waited: waited };
	}

	var api = { BIDDERS: BIDDERS, decide: decide };
	if ( typeof module !== 'undefined' ) {
		module.exports = api;
	} else {
		root.asbAuction = api;
	}
} )( this );
