<?php
/**
 * Writes reference/settings-schema.json of the soft-seo-setup skill from the plugin itself: every
 * settings group of every module of the build (running or not), its fields (type, default,
 * options, show_if, refers, secret), the modules with their dependencies, and the replace
 * variables. Read-only. Run it from the skill's folder on a site with Soft SEO active, best a clean one
 * with a custom post type that has an archive and a custom taxonomy (their fields differ):
 *
 *   wp eval-file scripts/dump_schema.php > reference/settings-schema.json
 *   python3 scripts/schema_md.py   # → reference/settings.md
 *
 * Sections per post type (pt_{type}) and taxonomy (tax_{taxonomy}) are folded into one pattern
 * section each: field IDs become pt_{post_type}_… / tax_{taxonomy}_…, with the types of this site
 * that have the field, because some fields exist only for some types (archives, primary taxonomy).
 * Option lists built from the site (pages, roles, post types) are marked dynamic, with a sample.
 */

use Softoria\SoftSEO\Admin\Fields\Form;
use Softoria\SoftSEO\Core\Modules;
use Softoria\SoftSEO\Core\Options;
use Softoria\SoftSEO\Core\Variables;
use Softoria\SoftSEO\SoftSEO;

if ( ! class_exists( SoftSEO::class ) ) {
	fwrite( STDERR, "Soft SEO is not active.\n" ); // phpcs:ignore WordPress.WP.AlternativeFunctions
	exit( 1 );
}

// Markup tags only: a description may name a tag in text ("the <title> tag"). The reference site's
// address becomes https://example.com, so the catalog says nothing about the site it was made on.
$soft_seo_scrub = array_filter(
	[
		untrailingslashit( home_url() )                                     => 'https://example.com',
		(string) get_bloginfo( 'name' )                                     => 'Example',
		(string) strtok( (string) wp_parse_url( home_url(), PHP_URL_HOST ), '.' ) => 'example',
	],
	static fn( string $to, int|string $from ): bool => '' !== (string) $from,
	ARRAY_FILTER_USE_BOTH
);
$soft_seo_text  = static fn( mixed $value ): string => trim( strtr( html_entity_decode( (string) preg_replace( '#</?(a|code|strong|em|b|i|br|span|p|kbd)\b[^>]*>#i', '', (string) $value ), ENT_QUOTES | ENT_HTML5, 'UTF-8' ), $soft_seo_scrub ) );

/** @return array<string, mixed> One field for the schema. */
$soft_seo_field = static function ( array $field, string $id ) use ( &$soft_seo_field, $soft_seo_text ): array {
	$out = [
		'id'    => $id,
		'type'  => (string) ( $field['type'] ?? 'text' ),
		'label' => $soft_seo_text( $field['label'] ?? '' ),
	];

	if ( '' !== $soft_seo_text( $field['description'] ?? '' ) ) {
		$out['description'] = $soft_seo_text( $field['description'] );
	}

	$out['default'] = Form::default_of( $field );

	if ( isset( $field['options'] ) ) {
		if ( $field['options'] instanceof \Closure ) {
			try {
				$options = (array) ( $field['options'] )();
			} catch ( \Throwable $e ) {
				$options = [];
			}

			$out['options'] = 'dynamic';
			$keys           = array_map( 'strval', array_keys( $options ) );

			// IDs (pages, attachments) mean nothing elsewhere: a sample. Slugs (schema types, roles,
			// post types) are worth the whole list, as seen on the reference site.
			if ( array_filter( $keys, static fn( string $k ): bool => '0' !== $k && ctype_digit( $k ) ) || count( $keys ) > 80 ) {
				$out['options_sample'] = array_slice( $keys, 0, 10 );
			} else {
				$out['options_seen'] = [];

				foreach ( $options as $key => $label ) {
					$out['options_seen'][ (string) $key ] = $soft_seo_text( is_array( $label ) ? ( $label['label'] ?? '' ) : $label );
				}
			}
		} else {
			$options = [];

			foreach ( (array) $field['options'] as $key => $label ) {
				$options[ (string) $key ] = $soft_seo_text( is_array( $label ) ? ( $label['label'] ?? '' ) : $label );
			}

			$out['options'] = $options;
		}
	}

	foreach ( [ 'show_if', 'refers', 'secret' ] as $key ) {
		if ( isset( $field[ $key ] ) ) {
			$out[ $key ] = $field[ $key ];
		}
	}

	if ( isset( $field['fallback'] ) ) {
		$out['fallback'] = 'the site\'s current default (empty = unchanged)';
	}

	if ( ! empty( $field['presets'] ) ) {
		$out['presets'] = array_values( array_map( static fn( mixed $p ): string => $soft_seo_text( is_array( $p ) ? ( $p['label'] ?? '' ) : '' ), (array) $field['presets'] ) );
	}

	foreach ( [ 'min', 'max', 'step', 'placeholder' ] as $key ) {
		if ( isset( $field['attributes'][ $key ] ) ) {
			$out[ 'placeholder' === $key ? 'example' : $key ] = $field['attributes'][ $key ];
		}
	}

	if ( 'repeater' === $out['type'] && ! empty( $field['fields'] ) ) {
		$out['fields'] = [];

		foreach ( (array) $field['fields'] as $sub ) {
			if ( ! empty( $sub['id'] ) ) {
				$out['fields'][] = $soft_seo_field( $sub, (string) $sub['id'] );
			}
		}
	}

	if ( ! empty( $field['sanitize'] ) ) {
		$out['custom_sanitize'] = true;
	}

	return $out;
};

/** @return array<string, mixed> A group with its sections (per-type sections folded). */
$soft_seo_group = static function ( string $group, array $settings ) use ( $soft_seo_field, $soft_seo_text ): array {
	$sections = [];
	$folded   = [];

	foreach ( (array) ( $settings['sections'] ?? [] ) as $section ) {
		$sid = (string) ( $section['id'] ?? '' );

		if ( preg_match( '/^(pt|tax)_(.+)$/', $sid, $m ) ) {
			$kind = 'pt' === $m[1] ? 'post_type' : 'taxonomy';
			$key  = $m[1] . '_{' . $kind . '}';

			$folded[ $key ] ??= [ 'id' => $key, 'title' => 'pt' === $m[1] ? 'Every post type' : 'Every taxonomy', 'pattern' => true, 'fields' => [], 'types' => [] ];
			$folded[ $key ]['types'][] = $m[2];

			foreach ( Form::fields( [ $section ] ) as $field ) {
				$fid = (string) ( $field['id'] ?? '' );

				if ( '' === $fid || 'html' === ( $field['type'] ?? '' ) ) {
					continue;
				}

				$pattern = (string) preg_replace( '/^' . preg_quote( $m[1] . '_' . $m[2] . '_', '/' ) . '/', $m[1] . '_{' . $kind . '}_', $fid );

				if ( ! isset( $folded[ $key ]['fields'][ $pattern ] ) ) {
					$entry = $soft_seo_field( $field, $pattern );

					// show_if names a field of the same type section: fold it too.
					if ( isset( $entry['show_if']['field'] ) ) {
						$entry['show_if']['field'] = (string) preg_replace( '/^' . preg_quote( $m[1] . '_' . $m[2] . '_', '/' ) . '/', $m[1] . '_{' . $kind . '}_', (string) $entry['show_if']['field'] );
					}

					$folded[ $key ]['fields'][ $pattern ] = $entry + [ 'present_for' => [] ];
				}

				$folded[ $key ]['fields'][ $pattern ]['present_for'][]          = $m[2];
				$folded[ $key ]['fields'][ $pattern ]['defaults_seen'][ $m[2] ] = Form::default_of( $field );

				// Choices that differ by type (a type's own taxonomies) are the site's, not the field's.
				$seen = $folded[ $key ]['fields'][ $pattern ]['options'] ?? null;

				if ( is_array( $seen ) && isset( $field['options'] ) && ! ( $field['options'] instanceof \Closure ) && array_keys( $seen ) !== array_map( 'strval', array_keys( (array) $field['options'] ) ) ) {
					$folded[ $key ]['fields'][ $pattern ]['options']      = 'dynamic';
					$folded[ $key ]['fields'][ $pattern ]['options_seen'] = $seen + array_map( $soft_seo_text, (array) $field['options'] );
				} elseif ( 'dynamic' === $seen && isset( $field['options'] ) && is_array( $field['options'] ) ) {
					$folded[ $key ]['fields'][ $pattern ]['options_seen'] += array_map( $soft_seo_text, $field['options'] );
				}
			}

			continue;
		}

		$fields = [];

		foreach ( Form::fields( [ $section ] ) as $field ) {
			if ( ! empty( $field['id'] ) && 'html' !== ( $field['type'] ?? '' ) ) {
				$fields[] = $soft_seo_field( $field, (string) $field['id'] );
			}
		}

		// A section with nothing stored (a preview of html fields only) has no keys to write.
		if ( ! $fields ) {
			continue;
		}

		$sections[] = array_filter(
			[
				'id'          => $sid,
				'title'       => $soft_seo_text( $section['title'] ?? '' ),
				'description' => $soft_seo_text( $section['description'] ?? '' ),
				'fields'      => $fields,
			],
			static fn( mixed $v ): bool => '' !== $v
		);
	}

	foreach ( $folded as $section ) {
		$all = count( $section['types'] );

		foreach ( $section['fields'] as $pattern => $field ) {
			// Only for some types (archives, a primary taxonomy …): keep which ones had it here.
			if ( count( $field['present_for'] ) === $all ) {
				unset( $section['fields'][ $pattern ]['present_for'] );
			}

			// A default that depends on the type (the default schema: post → article, the rest off):
			// the most common one stands as the default, the others are listed.
			$seen   = $field['defaults_seen'];
			$counts = array_count_values( array_map( 'wp_json_encode', $seen ) );
			unset( $section['fields'][ $pattern ]['defaults_seen'] );

			if ( count( $counts ) > 1 ) {
				arsort( $counts );
				$section['fields'][ $pattern ]['default']       = json_decode( (string) array_key_first( $counts ), true );
				$section['fields'][ $pattern ]['defaults_seen'] = $seen;
			}
		}

		$section['fields'] = array_values( $section['fields'] );
		$sections[]        = $section;
	}

	return [
		'group'      => $group,
		'title'      => $soft_seo_text( $settings['title'] ?? $group ),
		'capability' => (string) ( $settings['capability'] ?? 'soft_seo_general' ),
		'category'   => (string) ( $settings['category'] ?? '' ),
		'sections'   => $sections,
	];
};

$soft_seo_groups = [];

foreach ( [ 'general', 'titles' ] as $soft_seo_core ) {
	$soft_seo_provider = Options::provider( $soft_seo_core );

	if ( $soft_seo_provider ) {
		$soft_seo_groups[ $soft_seo_core ] = $soft_seo_group( $soft_seo_core, $soft_seo_provider->settings() );
	}
}

$soft_seo_modules = [];
$soft_seo_build   = Modules::build();

foreach ( Modules::instance()->every() as $soft_seo_id => $soft_seo_module ) {
	try {
		$soft_seo_settings = $soft_seo_module->settings();
	} catch ( \Throwable $soft_seo_error ) {
		$soft_seo_settings = [];
	}

	$soft_seo_modules[ $soft_seo_id ] = array_filter(
		[
			'id'              => (string) $soft_seo_id,
			'title'           => $soft_seo_text( $soft_seo_module->title() ),
			'description'     => $soft_seo_text( $soft_seo_module->description() ),
			'default_enabled' => $soft_seo_module->default_enabled(),
			'depends_on'      => array_values( $soft_seo_module->depends_on() ),
			'internal'        => $soft_seo_module->internal(),
			'in_build'        => null !== Modules::instance()->get( (string) $soft_seo_id ),
			'requires'        => $soft_seo_module->unavailable_reason() ? $soft_seo_text( $soft_seo_module->unavailable_reason() ) : null,
			'has_settings'    => ! empty( $soft_seo_settings['sections'] ),
		],
		static fn( mixed $v ): bool => null !== $v
	);

	if ( ! empty( $soft_seo_settings['sections'] ) ) {
		$soft_seo_groups[ $soft_seo_id ] = $soft_seo_group( (string) $soft_seo_id, $soft_seo_settings ) + [ 'module' => (string) $soft_seo_id ];
	}
}

$soft_seo_variables = [];

foreach ( Variables::all() as $soft_seo_name => $soft_seo_var ) {
	$soft_seo_variables[] = [
		'name'    => '%' . $soft_seo_name . '%',
		'label'   => $soft_seo_text( $soft_seo_var['label'] ),
		'example' => $soft_seo_text( $soft_seo_var['example'] ),
		'group'   => (string) $soft_seo_var['group'],
	];
}

echo wp_json_encode(
	[
		'generated'  => gmdate( 'Y-m-d' ),
		'plugin'     => (string) SoftSEO::info( 'version' ),
		'format'     => \Softoria\SoftSEO\Modules\Tools\Transfer::FORMAT,
		'note'       => 'Generated by scripts/dump_schema.php from the plugin. Do not edit by hand.',
		'modules'    => $soft_seo_modules,
		'groups'     => $soft_seo_groups,
		'variables'  => $soft_seo_variables,
	],
	JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE
) . "\n";
