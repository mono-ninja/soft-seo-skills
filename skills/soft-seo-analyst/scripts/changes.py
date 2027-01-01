#!/usr/bin/env python3
"""Check a changes.csv against the bundle it was made from.

    python3 changes.py check <changes.csv> --bundle <bundle> [--site N]

changes.csv columns: object, field, old, new, reason (reference/deliverables.md).
- object: post:ID / term:ID / user:ID of the bundle, or attachment:ID of media/images.csv;
- field: one of spec.CHANGE_FIELDS (image_alt / image_title / image_description for an attachment);
- old: the stored value as the bundle has it ('' = nothing stored, the object inherits its template). The
  plugin refuses a row whose current value is not `old`, so a row made before the site changed never
  overwrites an editor's work;
- new: the value to store, or DELETE to clear it;
- reason: one line, why (shown when the plugin checks the file).

The plugin applies the file in Tools -> Export for analysis -> Apply changes, or `wp soft-seo export apply`.
"""

import argparse
import collections
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bundle as B  # noqa: E402
import checks as C  # noqa: E402
import spec  # noqa: E402

CLEAR = 'DELETE'
SOCIAL = {
    'social_facebook_title': 'facebook_title', 'social_facebook_description': 'facebook_description',
    'social_twitter_title': 'twitter_title', 'social_twitter_description': 'twitter_description',
}


def primary_taxonomy(site, post_type):
    """The taxonomy a primary_term row is about: the type's setting; none chosen ('off') = category, as the plugin."""
    taxonomy = site.setting('titles', f'pt_{post_type}_primary_taxonomy') or 'off'
    return 'category' if taxonomy == 'off' else taxonomy


IMAGE_COLUMN = {'image_alt': 'alt', 'image_title': 'title', 'image_description': 'description'}
# "image of …", "picture showing …", "зображення з …": filler at the start of an alt.
IMAGE_FILLER = re.compile(r'^(an? |the )?(image|picture|photo|photograph|graphic|screenshot|зображення|картинка|фото)'
                          r'\s+(of|showing|with|з|із|на якому|на якій)\b', re.IGNORECASE)


def current(site, record, field):
    """The stored value of a field in the notation of changes.csv ('' = nothing stored)."""
    if field in IMAGE_COLUMN:
        return record.get(IMAGE_COLUMN[field]) or ''
    meta = record.get('meta') or {}
    if field == 'seo_title':
        return meta.get('title') or ''
    if field == 'seo_description':
        return meta.get('description') or ''
    if field == 'is_pillar_content':
        return 'yes' if meta.get('pillar') else 'no'
    if field == 'focus_keyword':
        return ','.join(meta.get('focus_keywords') or [])
    if field == 'robots':
        return ','.join(meta.get('robots') or [])
    if field == 'advanced_robots':
        return ','.join(f'{k}={v}' for k, v in (meta.get('advanced_robots') or {}).items())
    if field == 'canonical_url':
        return meta.get('canonical') or ''
    if field == 'primary_term':
        key = (record.get('primary_terms') or {}).get(primary_taxonomy(site, record.get('type')))
        return (site.objects().get(key) or {}).get('slug', '') if key else ''
    if field in SOCIAL:
        return meta.get(SOCIAL[field]) or ''
    redirect = meta.get('redirect') or {}
    if field == 'redirect_to':
        return redirect.get('url') or ''
    if field == 'redirect_type':
        return str(redirect.get('code') or '')
    raise KeyError(field)


def same(field, a, b):
    if field == 'image_description':
        return (a or '').replace('\r\n', '\n').strip() == (b or '').replace('\r\n', '\n').strip()
    if field == 'is_pillar_content':
        return (a or 'no').lower() == (b or 'no').lower()
    if field in ('robots', 'focus_keyword', 'advanced_robots'):
        return [p.strip() for p in (a or '').split(',') if p.strip()] == \
            [p.strip() for p in (b or '').split(',') if p.strip()]
    return (a or '').strip() == (b or '').strip()


def resolved_length(site, record, text):
    """Length of a title / description after the common variables, or None when others remain."""
    separator = site.setting('titles', 'title_separator') or '-'
    brand = site.setting('titles', 'website_name') or B.nested(site.manifest, 'site', 'name', default='')
    text = text.replace('%sep%', separator).replace('%sitename%', brand).replace('%page%', '')
    text = text.replace('%title%', record.get('title') or record.get('name') or '')
    text = re.sub(r'\s+', ' ', text).strip()
    return None if re.search(r'%[a-z_]+(\([^)]*\))?%', text) else len(text)


class Problems:
    def __init__(self):
        self.items = []

    def add(self, level, line, row, message):
        self.items.append((level, line, row.get('object', ''), row.get('field', ''), message))

    @property
    def errors(self):
        return [p for p in self.items if p[0] == 'error']


def read(path):
    with open(path, encoding='utf-8-sig', newline='') as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)


def check_rows(site, header, rows):
    problems = Problems()
    missing = [c for c in spec.CHANGES_COLUMNS if c not in header]
    if missing:
        problems.add('error', 1, {}, f'columns missing: {missing}')
        return problems, set()
    objects = site.objects()
    seen = set()
    bad_lines = set()
    by_object = collections.defaultdict(dict)
    for line, row in enumerate(rows, start=2):
        by_object[row.get('object', '')][row.get('field', '')] = row
    for line, row in enumerate(rows, start=2):
        before = len(problems.errors)
        key, field = (row.get('object') or '').strip(), (row.get('field') or '').strip()
        old, new = row.get('old') or '', row.get('new') or ''
        kind = key.split(':', 1)[0]
        record = site.images().get(key) if kind == 'attachment' else objects.get(key)
        if kind not in ('post', 'term', 'user', 'attachment') or record is None:
            problems.add('error', line, row, 'object not in the bundle (post:ID, term:ID, user:ID, or attachment:ID '
                                             'of media/images.csv)')
        elif field not in spec.CHANGE_FIELDS:
            problems.add('error', line, row, f'field must be one of {sorted(spec.CHANGE_FIELDS)}')
        elif kind not in spec.CHANGE_FIELDS[field]:
            problems.add('error', line, row, f'{field} does not apply to a {kind}')
        elif (key, field) in seen:
            problems.add('error', line, row, 'the same object and field twice')
        else:
            seen.add((key, field))
            stored = current(site, record, field)
            if not same(field, old, stored):
                problems.add('error', line, row, f'old {old!r} is not the stored value {stored!r} '
                                                 '(copy old from the bundle; the site may have changed)')
            if new != CLEAR:
                validate(site, record, field, new, by_object[key], problems, line, row)
            if new == CLEAR and not stored:
                problems.add('warning', line, row, 'DELETE of a field that holds nothing')
            elif same(field, new, stored):
                problems.add('warning', line, row, 'new equals the stored value')
        if not (row.get('reason') or '').strip():
            problems.add('warning', line, row, 'no reason given')
        if len(problems.errors) > before:
            bad_lines.add(line)
    return problems, bad_lines


def validate(site, record, field, new, siblings, problems, line, row):
    if field in IMAGE_COLUMN:
        validate_image(record, field, new, problems, line, row)
    elif field == 'robots':
        parts = [p.strip() for p in new.split(',') if p.strip()]
        unknown = [p for p in parts if p not in spec.ROBOTS_DIRECTIVES]
        if unknown:
            problems.add('error', line, row, f'unknown robots directives {unknown}')
        if {'index', 'noindex'} <= set(parts) or {'follow', 'nofollow'} <= set(parts):
            problems.add('error', line, row, 'contradicting robots directives')
    elif field == 'advanced_robots':
        for pair in [p for p in new.split(',') if p.strip()]:
            name = pair.split('=', 1)[0].strip()
            if '=' not in pair or name not in spec.ADVANCED_ROBOTS_KEYS:
                problems.add('error', line, row, f'advanced_robots takes {spec.ADVANCED_ROBOTS_KEYS} as k=v')
    elif field == 'is_pillar_content':
        if new.lower() not in ('yes', 'no'):
            problems.add('error', line, row, 'is_pillar_content is yes or no')
    elif field == 'canonical_url':
        if not re.match(r'^https?://', new):
            problems.add('error', line, row, 'canonical_url must be an absolute URL')
    elif field == 'redirect_type':
        if new not in spec.ENUMS['redirect_code']:
            problems.add('error', line, row, f"redirect_type is one of {spec.ENUMS['redirect_code']}")
        elif new in ('301', '302', '307'):
            target = siblings.get('redirect_to', {}).get('new') or current(site, record, 'redirect_to')
            if not target or target == CLEAR:
                problems.add('error', line, row, f'redirect {new} needs a redirect_to')
    elif field == 'redirect_to':
        code = siblings.get('redirect_type', {}).get('new') or current(site, record, 'redirect_type')
        if not code or code == CLEAR:
            problems.add('error', line, row, 'redirect_to needs a redirect_type (the import applies both together)')
    elif field == 'primary_term':
        taxonomy = primary_taxonomy(site, record.get('type'))
        slugs = {o.get('slug') for o in site.objects().values() if o.get('taxonomy') == taxonomy}
        if new not in slugs:
            problems.add('error', line, row, f'no {taxonomy} with slug {new!r} in the bundle '
                                             '(an unknown slug clears the primary term)')
    elif field in ('seo_title', 'seo_description', 'social_facebook_title', 'social_twitter_title',
                   'social_facebook_description', 'social_twitter_description'):
        limit = C.TITLE_MAX if field.endswith('title') else C.DESCRIPTION_MAX
        length = resolved_length(site, record, new)
        if length is None:
            problems.add('warning', line, row, 'length not checked: variables other than %sep% %sitename% %title%')
        elif length > limit:
            problems.add('warning', line, row, f'{length} characters after variables (limit {limit})')


def validate_image(record, field, new, problems, line, row):
    """The plugin refuses markup and line breaks in alt / title; the rest are the method's warnings."""
    text = new.strip()
    if field in ('image_alt', 'image_title') and (re.search(r'[\r\n]', new) or re.search(r'<[a-zA-Z/!]', new)):
        problems.add('error', line, row, f'{field} is one line of plain text (no HTML, no line breaks)')
    if field == 'image_description' and re.search(r'<[a-zA-Z/!]', new):
        problems.add('warning', line, row, 'HTML in a description: write plain text')
    limit = {'image_alt': spec.IMAGE_ALT_MAX, 'image_title': spec.IMAGE_TITLE_MAX,
             'image_description': spec.IMAGE_DESCRIPTION_MAX}[field]
    if len(text) > limit:
        problems.add('warning', line, row, f'{len(text)} characters (keep {field} within {limit})')
    stem = re.sub(r'[\s_-]+', ' ', os.path.splitext(record.get('file') or '')[0]).strip().lower()
    if field == 'image_alt':
        if IMAGE_FILLER.match(text):
            problems.add('warning', line, row, 'alt starts with "image of" or the like: say what it shows')
        if stem and re.sub(r'[\s_-]+', ' ', text).strip().lower() == stem:
            problems.add('warning', line, row, 'alt is the file name')
        if text and text == (record.get('title') or '').strip() and record.get('title_is_filename') != '1':
            problems.add('warning', line, row, 'alt equals the title: the alt should say what the image shows here')
    old = current(None, record, field)
    if old.strip() and not (field == 'image_title' and record.get('title_is_filename') == '1'):
        problems.add('warning', line, row, f'overwrites a text an editor wrote ({old[:60]!r})')


def pick_site(path, blog_id):
    _kind, sites = B.open_bundle(path)
    if blog_id is None:
        if len(sites) > 1:
            raise SystemExit('a network bundle: pass --site BLOG_ID')
        return sites[0]
    for index, site in enumerate(sites, start=1):
        if str(B.nested(site.manifest, 'site', 'blog_id', default=index)) == str(blog_id):
            return site
    raise SystemExit(f'no site {blog_id} in the bundle')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=['check'])
    parser.add_argument('changes')
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--site', help='blog_id in a network bundle')
    args = parser.parse_args(argv)
    site = pick_site(args.bundle, args.site)
    header, rows = read(args.changes)
    problems, _bad_lines = check_rows(site, header, rows)
    for level, line, obj, field, message in problems.items:
        print(f'{level.upper():7} line {line:<4} {obj:12} {field:28} {message}', file=sys.stderr)
    print(f'{len(rows)} rows, {len(problems.errors)} error(s), '
          f'{len(problems.items) - len(problems.errors)} warning(s)', file=sys.stderr)
    return 1 if problems.errors else 0


if __name__ == '__main__':
    sys.exit(main())
