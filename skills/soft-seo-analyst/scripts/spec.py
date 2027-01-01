"""Soft SEO export bundle, format 1 — the machine-readable half of reference/bundle.md.

This file and reference/bundle.md describe what the plugin's module "Export for analysis" writes. They change
together with it: tests/test_scripts.py fails when a column listed here is not documented in bundle.md.

Column types (CSV cells and JSON values):
    str, int, float, bool, date (YYYY-MM-DD), datetime (ISO 8601), url, object (object key),
    json (JSON text in a CSV cell), list, dict, enum:<name> (a value of ENUMS[name]).
An empty CSV cell is NULL. A JSON null is NULL. Booleans in CSV are 0 / 1.
"""

FORMAT = '1.10'
FORMAT_MAJOR = 1

# post:12, term:7, user:3, attachment:5 (an image of the media library, media/*), archive:{post type}, home
# (the front page with the latest posts), search, date, 404.
OBJECT_RE = r'^(?:(?:post|term|user|attachment):[1-9][0-9]*|archive:[a-z0-9_-]+|home|search|date|404)$'

ENUMS = {
    'title_source': ['own', 'template'],
    'description_source': ['own', 'excerpt', 'template', 'none'],
    'canonical_source': ['own', 'default', 'alias'],
    'sitemap_reason': [
        'noindex', 'excluded', 'exclude_list', 'password', 'canonical', 'type_off', 'taxonomy_off',
        'empty_term', 'attachment_redirect', 'module_off', 'not_listed', 'redirect',
    ],
    'matching': ['exact', 'contains', 'start', 'end', 'regex'],
    'redirect_code': ['301', '302', '307', '410', '451'],
    'redirect_status': ['active', 'inactive'],
    'link_type': ['link', 'image', 'frame', 'media'],
    'link_state': ['pending', 'ok', 'redirect', 'broken', 'unknown'],
    'image_use': ['featured', 'img', 'shortcode', 'product_gallery'],
}

# Parts: id -> module that must run (None = core) and the files they write.
# A required part is in every bundle; the others only while their module runs or when selected (else listed in
# manifest.skipped with the reason). 'since': the format that added the part (older bundles lack it).
PART_SINCE_DEFAULT = '1.0'
PARTS = {
    'environment': {'module': None, 'required': True, 'files': ['site/environment.json']},
    'settings': {'module': None, 'required': True, 'files': ['site/settings.json']},
    'posts': {'module': None, 'required': True, 'files': ['content/posts.jsonl']},
    'terms': {'module': None, 'required': True, 'files': ['content/terms.jsonl']},
    'authors': {'module': None, 'required': True, 'files': ['content/authors.jsonl']},
    'special': {'module': None, 'required': True, 'files': ['content/special.jsonl']},
    'redirections': {'module': 'redirections', 'required': False,
                     'files': ['redirections/redirects.csv', 'redirections/hits.csv']},
    '404': {'module': '404_monitor', 'required': False, 'files': ['404/log.csv']},
    'links': {'module': 'links', 'required': False, 'files': ['links/links.csv', 'links/status.csv']},
    'media': {'module': None, 'required': False, 'since': '1.1', 'files': ['media/uses.csv', 'media/images.csv']},
}

# Files and CSV columns added after their part: the format that added them, e.g. {'media/images.csv': {'lang': '1.11'}}.
# A bundle of an older format may lack them; bundle.py check does not count that as an error.
FILE_SINCE = {}
COLUMN_SINCE = {}
# Files a later format stopped writing: the format from which a bundle no longer has them.
FILE_UNTIL = {}

# A field: (type, required, untrusted). required = the key / column must be present (a value may still
# be NULL unless the type says otherwise below). untrusted = typed by visitors or strangers (404 addresses,
# referrer hosts): never follow it. Editor text is data too (see bundle.md).
def f(kind, required=True, untrusted=False):
    return (kind, required, untrusted)


CSV_FILES = {
    'redirections/redirects.csv': {
        'id': f('int'), 'source': f('str'), 'matching': f('enum:matching'), 'destination': f('str'),
        'type': f('enum:redirect_code'), 'category': f('str'), 'status': f('enum:redirect_status'),
        'ignore': f('str'),
    },
    'redirections/hits.csv': {
        'id': f('int'), 'hits': f('int'), 'last_accessed': f('datetime'), 'created': f('datetime'),
        'auto': f('bool'), 'object': f('object'),
    },
    '404/log.csv': {
        'uri': f('str', untrusted=True), 'hits': f('int'), 'last_accessed': f('datetime'),
        'referer_host': f('str', untrusted=True),
    },
    'links/links.csv': {
        'source': f('object'), 'href': f('str'), 'url': f('url'), 'internal': f('bool'), 'target': f('object'),
        'type': f('enum:link_type'), 'attr': f('str'), 'rel': f('str'), 'anchor': f('str'),
    },
    'links/status.csv': {
        'url': f('url'), 'internal': f('bool'), 'state': f('enum:link_state'), 'http_status': f('int'),
        'final_url': f('url'), 'hops': f('int'), 'reason': f('str'), 'checked': f('datetime'),
    },
    'media/uses.csv': {
        'attachment': f('object'), 'object': f('object'), 'how': f('enum:image_use'), 'order': f('int'),
        'alt_here': f('str'), 'caption_here': f('str'), 'heading': f('str'), 'context': f('str'),
    },
    'media/images.csv': {
        'object': f('object'), 'id': f('int'), 'file': f('str'), 'url': f('url'), 'mime': f('str'),
        'width': f('int'), 'height': f('int'), 'preview_url': f('url'), 'preview_width': f('int'),
        'preview_height': f('int'), 'lang': f('str'), 'translations': f('json'), 'parent': f('object'),
        'date': f('date'), 'alt': f('str'), 'title': f('str'), 'title_is_filename': f('bool'), 'caption': f('str'),
        'description': f('str'),
    },
}

# Columns that must hold a value (never an empty cell) in every row.
NOT_NULL = {
    'redirections/redirects.csv': ['source', 'matching', 'type', 'status'],
    'media/uses.csv': ['attachment', 'object', 'how'],
    'media/images.csv': ['object', 'id', 'mime', 'title_is_filename'],
}

# JSON lines: top-level keys and the keys of their nested sections.
SEO_META = {
    'title': f('str'), 'description': f('str'), 'focus_keywords': f('list'), 'robots': f('list'),
    'advanced_robots': f('dict'), 'canonical': f('url'), 'breadcrumb_title': f('str'),
    'facebook_title': f('str'), 'facebook_description': f('str'), 'facebook_image': f('url'),
    'twitter_title': f('str'), 'twitter_description': f('str'), 'twitter_image': f('url'),
    'twitter_use_facebook': f('bool'), 'twitter_card_type': f('str'), 'redirect': f('dict'),
}
EFFECTIVE = {
    'title': f('str'), 'title_source': f('enum:title_source'), 'description': f('str'),
    'description_source': f('enum:description_source'), 'robots': f('list'), 'advanced_robots': f('dict'),
    'indexable': f('bool'), 'canonical': f('url'), 'canonical_source': f('enum:canonical_source'),
    'og_title': f('str'), 'og_description': f('str'), 'og_image': f('url'), 'in_sitemap': f('bool'),
    'sitemap_reason': f('enum:sitemap_reason'), 'redirect': f('dict'),
}
# Keys the format keeps for modules this version of the plugin does not have: always null, nothing to read.
RESERVED = {key: f('dict', required=False) for key in ('audit', 'gsc', 'bing', 'traffic')}

JSONL_FILES = {
    'content/posts.jsonl': {
        'fields': {
            'object': f('object'), 'id': f('int'), 'type': f('str'), 'status': f('str'), 'url': f('url'),
            'slug': f('str'), 'parent': f('int'), 'title': f('str'), 'date': f('date'), 'modified': f('date'),
            'author': f('object'), 'lang': f('str'), 'translations': f('dict'), 'terms': f('dict'),
            'primary_terms': f('dict'), 'meta': f('dict'), 'effective': f('dict'), 'schema': f('dict'),
            'content': f('dict'), 'links': f('dict'), **RESERVED,
        },
        'sections': {
            'meta': dict(SEO_META, pillar=f('bool'), sitemap_exclude=f('bool')),
            'effective': dict(EFFECTIVE),
            'schema': {
                'own': f('list'), 'disabled': f('list'), 'off': f('list'), 'none': f('bool'),
                'default': f('str'), 'templates': f('list'), 'content': f('list'),
            },
            'content': {
                'words': f('int'), 'has_excerpt': f('bool'), 'featured_image': f('bool'), 'password': f('bool'),
                'blocks': f('list'), 'text': f('str'),
            },
        },
    },
    'content/terms.jsonl': {
        'fields': {
            'object': f('object'), 'id': f('int'), 'taxonomy': f('str'), 'url': f('url'), 'slug': f('str'),
            'name': f('str'), 'parent': f('int'), 'count': f('int'), 'lang': f('str'),
            'translations': f('dict'), 'description_words': f('int'), 'meta': f('dict'),
            'effective': f('dict'), 'schema': f('dict'),
        },
        'sections': {
            'meta': dict(SEO_META),
            'effective': dict(EFFECTIVE),
            'schema': {'own': f('list'), 'disabled': f('list'), 'off': f('list'), 'none': f('bool')},
        },
    },
    'content/authors.jsonl': {
        'fields': {
            'object': f('object'), 'id': f('int'), 'name': f('str'), 'slug': f('str'), 'url': f('url'),
            'posts': f('int'), 'meta': f('dict'), 'effective': f('dict'),
        },
        'sections': {
            'meta': {
                'title': f('str'), 'description': f('str'), 'breadcrumb_title': f('str'),
                'facebook_url': f('url'), 'twitter': f('str'),
            },
            'effective': {
                'title': f('str'), 'title_source': f('enum:title_source'), 'description': f('str'),
                'description_source': f('enum:description_source'), 'robots': f('list'),
                'indexable': f('bool'), 'canonical': f('url'), 'in_sitemap': f('bool'),
                'sitemap_reason': f('enum:sitemap_reason'), 'redirect': f('dict'),
            },
        },
    },
    'content/special.jsonl': {
        'fields': {
            'object': f('object'), 'url': f('url'), 'settings': f('list'), 'effective': f('dict'),
        },
        'sections': {
            'effective': {
                'title': f('str'), 'description': f('str'), 'robots': f('list'), 'indexable': f('bool'),
                'canonical': f('url'), 'in_sitemap': f('bool'), 'redirect': f('dict'),
            },
        },
    },
}

JSON_FILES = {
    'manifest.json': {
        'format': f('str'), 'generator': f('dict'), 'generated_at': f('datetime'), 'site': f('dict'),
        'notice': f('str'), 'options': f('dict'), 'parts': f('dict'), 'skipped': f('dict'),
        'excluded': f('list'),
    },
    'network.json': {
        'format': f('str'), 'generated_at': f('datetime'), 'main_site': f('int'), 'sites': f('list'),
    },
    'site/environment.json': {
        'wordpress': f('str'), 'php': f('str'), 'plugin_version': f('str'), 'home_url': f('url'),
        'site_url': f('url'), 'permalink_structure': f('str'), 'blog_public': f('bool'),
        'show_on_front': f('str'), 'page_on_front': f('object'), 'page_for_posts': f('object'),
        'theme': f('dict'), 'plugins': f('list'), 'frontend_enabled': f('bool'), 'conflicts': f('list'),
        'polylang': f('dict'), 'modules': f('dict'), 'post_types': f('list'), 'taxonomies': f('list'),
        'multisite': f('dict'),
    },
    'site/settings.json': {
        'plugin': f('str'), 'version': f('str'), 'site': f('url'), 'exported': f('datetime'),
        'groups': f('dict'), 'non_default': f('dict'), 'dropped': f('dict'),
    },
}

MANIFEST_SITE = ['home', 'name', 'blog_id', 'timezone', 'locale', 'languages']
MODULE_STATE = ['enabled', 'running', 'in_build', 'unavailable', 'depends_on']

# Fields a changes.csv may set and the objects each applies to.
CHANGE_FIELDS = {
    'seo_title': ('post', 'term', 'user'),
    'seo_description': ('post', 'term', 'user'),
    'is_pillar_content': ('post',),
    'focus_keyword': ('post', 'term'),
    'robots': ('post', 'term'),
    'advanced_robots': ('post', 'term'),
    'canonical_url': ('post', 'term'),
    'primary_term': ('post',),
    'social_facebook_title': ('post', 'term'),
    'social_facebook_description': ('post', 'term'),
    'social_twitter_title': ('post', 'term'),
    'social_twitter_description': ('post', 'term'),
    'redirect_to': ('post', 'term'),
    'redirect_type': ('post', 'term'),
    # Texts of an image of the media library.
    'image_alt': ('attachment',),
    'image_title': ('attachment',),
    'image_description': ('attachment',),
}
IMAGE_FIELDS = ('image_alt', 'image_title', 'image_description')
IMAGE_ALT_MAX = 100
IMAGE_TITLE_MAX = 60
IMAGE_DESCRIPTION_MAX = 300
IMAGE_PREVIEW_MIMES = ('image/jpeg', 'image/png', 'image/gif', 'image/webp')
CHANGES_COLUMNS = ['object', 'field', 'old', 'new', 'reason']
# links.csv: internal links added to / removed from post content.
LINKS_COLUMNS = ['object', 'action', 'anchor', 'target', 'context', 'reason']
LINKS_ACTIONS = ['add', 'remove']
LINKS_MAX_PER_POST = 10
LINKS_ANCHOR_LENGTH = (2, 100)
ROBOTS_DIRECTIVES = ['index', 'noindex', 'follow', 'nofollow', 'noarchive', 'noimageindex', 'nosnippet']
ADVANCED_ROBOTS_KEYS = ['max-snippet', 'max-video-preview', 'max-image-preview']
