<?php
namespace FiveSites;

final class Desk {

	public const LABELS = array(
		'templates'    => 'Twig render',
		'crm'          => 'Form to CRM',
		'redirects'    => 'Redirects',
		'dependencies' => 'Composer lock',
	);

	public function __construct(
		private array $sites,
		private array $data,
		private string $views,
		private $render
	) {}

	public function changes(): array {
		$list = array();
		foreach ( $this->data['changes'] as $id => $change ) {
			$list[] = array( 'id' => $id ) + array_intersect_key( $change, array_flip( array( 'team', 'title', 'summary' ) ) );
		}
		return $list;
	}

	public function check( string $id, bool $fixed ): ?array {
		$change = $this->data['changes'][ $id ] ?? null;
		if ( ! $change ) {
			return null;
		}
		$rows = array();
		foreach ( $this->sites as $slug => $site ) {
			$state = $this->state( $slug, $site, $change, $fixed );
			$page  = Checks::templates( $state['site'], $state['files'], $this->render );
			$found = array(
				'templates'    => $page['problems'],
				'crm'          => Checks::crm( $state['site']['form'], $state['map'], $state['schema'] ),
				'redirects'    => Checks::redirects( $state['redirects'], $state['site']['pages'] ),
				'dependencies' => Checks::dependencies( $state['lock'], $site['packages'] ),
			);
			$rows[] = array(
				'slug'    => $slug,
				'name'    => $site['name'],
				'results' => $found,
				'preview' => $page['html'],
			);
		}
		$failed = count( array_filter( $rows, fn( $row ) => array_merge( ...array_values( $row['results'] ) ) ) );
		return array(
			'change' => $id,
			'fixed'  => $fixed,
			'labels' => self::LABELS,
			'sites'  => $rows,
			'failed' => $failed,
			'diff'   => $this->diff( $change, $fixed ),
			'fix'    => $change['fix'],
		);
	}

	/** The server runs the checks again, so a blocked change cannot be released by calling this directly. */
	public function release( string $id, bool $fixed ): ?array {
		$report = $this->check( $id, $fixed );
		if ( ! $report ) {
			return null;
		}
		if ( $report['failed'] ) {
			return array( 'released' => false, 'reason' => "{$report['failed']} of 5 sites fail a check." );
		}
		$change = $this->data['changes'][ $id ];
		$purge  = array();
		foreach ( $this->sites as $site ) {
			$purge[] = array(
				'site' => $site['name'],
				'urls' => $change['purge'] ? array_values( array_intersect( $site['pages'], $change['purge'] ) ) : $site['pages'],
			);
		}
		return array(
			'released' => true,
			'steps'    => $change['steps'],
			'purge'    => $purge,
		);
	}

	private function state( string $slug, array $site, array $change, bool $fixed ): array {
		$files = array();
		foreach ( array( 'hero', 'form' ) as $component ) {
			$files[ $component ] = "components/$component.twig";
		}
		foreach ( $change['templates'] ?? array() as $component ) {
			$files[ $component ] = ( $fixed ? 'fixed' : 'candidate' ) . "/$component.twig";
		}
		$patch = $change[ $fixed ? 'fixed' : 'candidate' ] ?? array();
		if ( isset( $patch['form_field'] ) ) {
			$site['form']['fields'][]                                  = $patch['form_field'];
			$site['form']['sample'][ $patch['form_field']['name'] ] = $site['size_answer'];
		}
		$map = $this->data['crm_map'];
		if ( isset( $patch['map'] ) && ! in_array( $slug, $patch['map_skips'] ?? array(), true ) ) {
			$map = array_merge( $map, $patch['map'] );
		}
		$redirects = $site['redirects'];
		foreach ( $patch['remove_redirects'] ?? array() as $from ) {
			unset( $redirects[ $from ] );
		}
		$redirects = array_merge( $redirects, $patch['redirects'][ $slug ] ?? array() );
		$site['pages'] = array_merge( $site['pages'], $patch['pages'][ $slug ] ?? array() );
		return array(
			'site'      => $site,
			'files'     => $files,
			'map'       => $map,
			'schema'    => array_merge( $this->data['crm_schema'], $patch['schema'] ?? array() ),
			'redirects' => $redirects,
			'lock'      => array_replace( $this->data['lock'], $patch['lock'] ?? array() ),
		);
	}

	private function diff( array $change, bool $fixed ): array {
		$diff = array();
		foreach ( $change['templates'] ?? array() as $component ) {
			$diff[] = array(
				'file'   => "$component.twig",
				'before' => file_get_contents( $this->views . "components/$component.twig" ),
				'after'  => file_get_contents( $this->views . ( $fixed ? 'fixed' : 'candidate' ) . "/$component.twig" ),
			);
		}
		if ( ! $diff ) {
			$patch  = $change[ $fixed ? 'fixed' : 'candidate' ];
			$diff[] = array(
				'file'   => $change['file'],
				'before' => $change['before'],
				'after'  => json_encode( array_diff_key( $patch, array( 'pages' => 1, 'form_field' => 1, 'schema' => 1 ) ), JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES ),
			);
		}
		return $diff;
	}
}
