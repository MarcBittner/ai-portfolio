( function ( blocks, element, blockEditor, components, ServerSideRender ) {
	var el = element.createElement;
	var sizes = {
		mobile: [ '300x250', '320x50', '320x100', '336x280' ],
		tablet: [ '300x250', '468x60', '728x90' ],
		desktop: [ '300x250', '728x90', '970x250', '970x90' ]
	};

	blocks.registerBlockType( 'asb/ad-slot', {
		edit: function ( props ) {
			var controls = Object.keys( sizes ).map( function ( device ) {
				return el( components.SelectControl, {
					key: device,
					label: device + ' size',
					value: props.attributes[ device ],
					options: sizes[ device ].map( function ( s ) { return { label: s, value: s }; } ),
					onChange: function ( value ) {
						var next = {};
						next[ device ] = value;
						props.setAttributes( next );
					}
				} );
			} );
			controls.unshift( el( components.TextControl, {
				key: 'name',
				label: 'Slot name',
				value: props.attributes.name,
				onChange: function ( value ) { props.setAttributes( { name: value } ); }
			} ) );
			return el( 'div', blockEditor.useBlockProps(),
				el( blockEditor.InspectorControls, {}, el( components.PanelBody, { title: 'Sizes' }, controls ) ),
				el( 'p', {}, 'Ad slot "' + props.attributes.name + '": ' + props.attributes.mobile + ' phone, ' + props.attributes.tablet + ' tablet, ' + props.attributes.desktop + ' desktop' )
			);
		},
		save: function () { return null; }
	} );

	blocks.registerBlockType( 'asb/more-stories', {
		edit: function () {
			return el( 'div', blockEditor.useBlockProps(), el( ServerSideRender, { block: 'asb/more-stories' } ) );
		},
		save: function () { return null; }
	} );
} )( window.wp.blocks, window.wp.element, window.wp.blockEditor, window.wp.components, window.wp.serverSideRender );
