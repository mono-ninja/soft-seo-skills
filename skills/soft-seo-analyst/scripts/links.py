#!/usr/bin/env python3
"""Check a links.csv (internal links to add to / remove from post content) against the bundle it was made from.

    python3 links.py check <links.csv> --bundle <bundle> [--site N]

links.csv columns: object, action, anchor, target, context, reason (reference/deliverables.md).
- object: post:ID of the bundle (links go into posts and pages only);
- action: add (default when empty) or remove;
- anchor: the exact words to link, 2-100 characters, taken from the post's own text (never new text);
- target: post:ID / term:ID of the bundle, or an absolute URL of this site;
- context: the sentence around the anchor, copied from content.text (export with --content). The plugin finds the
  anchor only inside it and refuses the row when the post's text no longer contains it (a conflict);
- reason: one line, why.

The plugin applies it in Tools -> Export for analysis -> Apply links, or `wp soft-seo export apply-links`. It links
the first whole-word occurrence of the anchor inside the context. It also refuses what this script cannot see:
anchors in headings, existing links, buttons, raw HTML, Gutenberg blocks other than paragraphs and lists, inside
shortcodes not known to print HTML, or across formatting (<strong>); and posts open in the editor.
"""

import argparse
import collections
import csv
import html
import os
import re
import sys
import unicodedata
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bundle as B  # noqa: E402
import changes as C  # noqa: E402
import spec  # noqa: E402

SPACE = re.compile('[' + chr(92) + 's' + chr(0x200B) + chr(0xFEFF) + ']+')  # whitespace, zero-width space, BOM
TEXT_LIMIT = 20000  # the export cuts content.text here
# Scripts written without spaces between words (Thai, Lao, Tibetan, Myanmar, Khmer, kana, CJK): no word boundaries.
NO_SPACES = ((0x0E00, 0x0FFF), (0x1000, 0x109F), (0x1780, 0x17FF), (0x3040, 0x30FF), (0x3400, 0x9FFF), (0xF900, 0xFAFF))
OBJECT = re.compile(r'^post:[1-9][0-9]*$')
TARGET = re.compile(r'^(post|term):[1-9][0-9]*$')


def squeeze(text):
    """As the plugin compares text: entities decoded, every kind of whitespace dropped."""
    return SPACE.sub('', html.unescape(text or ''))


def wordy(char):
    """A character that continues a word in a script written with spaces between words."""
    if any(low <= ord(char) <= high for low, high in NO_SPACES):
        return False
    return char.isalnum() or char == '_' or unicodedata.category(char).startswith('M')


def whole_word(anchor, context):
    """Whether some occurrence of the anchor in the context starts and ends at a word boundary."""
    text = ' '.join(html.unescape(context).split())
    find = ' '.join(html.unescape(anchor).split())
    at = text.find(find)
    while at != -1:
        end = at + len(find)
        before = at == 0 or not wordy(text[at - 1]) or not wordy(text[at])
        after = end == len(text) or not wordy(text[end]) or not wordy(text[end - 1])
        if before and after:
            return True
        at = text.find(find, at + 1)
    return False


def norm_url(url):
    parts = urllib.parse.urlsplit((url or '').strip())
    if not parts.netloc:
        return (url or '').strip().rstrip('/')
    return f'{(parts.scheme or "https").lower()}://{parts.netloc.lower()}{parts.path.rstrip("/")}' + \
        (f'?{parts.query}' if parts.query else '')


def host(url):
    return re.sub(r'^www\.', '', urllib.parse.urlsplit(url or '').netloc.lower().split(':')[0])


def site_hosts(site):
    homes = [B.nested(site.manifest, 'site', 'home', default='')]
    homes += [lang.get('home', '') for lang in B.nested(site.environment, 'polylang', 'languages', default=[]) or []]
    return {host(h) for h in homes if h}


def resolve(site, objects, by_url, target):
    """(record or None, url, problem)."""
    if TARGET.match(target):
        record = objects.get(target)
        if record is None:
            return None, '', 'target not in the bundle'
        if target.startswith('post:') and record.get('status') != 'publish':
            return None, '', 'the target is not published'
        return record, record.get('url') or '', ''
    if not re.match(r'^https?://[^\s/]+', target):
        return None, '', 'target is post:ID, term:ID or an absolute URL of this site'
    if host(target) not in site_hosts(site):
        return None, '', 'the target URL is not on this site: links.csv adds internal links only'
    return by_url.get(norm_url(target)), target, ''


def check_rows(site, header, rows):
    problems = C.Problems()
    missing = [c for c in spec.LINKS_COLUMNS if c not in header]
    if missing:
        problems.add('error', 1, {}, f'columns missing: {missing}')
        return problems
    objects = site.objects()
    by_url = {norm_url(r.get('url')): r for r in objects.values() if r.get('url')}
    linked = collections.defaultdict(set)
    for row in site.rows('links/links.csv') or []:
        if row.get('type') == 'link':
            linked[row.get('source')].update(x for x in (row.get('target'), norm_url(row.get('url'))) if x)
    seen = set()
    adds = collections.Counter()
    low, high = spec.LINKS_ANCHOR_LENGTH
    for line, row in enumerate(rows, start=2):
        key = (row.get('object') or '').strip()
        action = (row.get('action') or '').strip().lower() or 'add'
        anchor, context = (row.get('anchor') or '').strip(), (row.get('context') or '').strip()
        target = (row.get('target') or '').strip()
        row = dict(row, field=action)  # Problems prints object + field
        record = objects.get(key) if OBJECT.match(key) else None
        if record is None:
            problems.add('error', line, row, 'object must be a post:ID of the bundle (links go into posts only)')
            continue
        if action not in spec.LINKS_ACTIONS:
            problems.add('error', line, row, f'action must be one of {spec.LINKS_ACTIONS}')
            continue
        if not low <= len(anchor) <= high:
            problems.add('error', line, row, f'the anchor must be {low} to {high} characters long')
            continue
        if squeeze(anchor) not in squeeze(context):
            problems.add('error', line, row, 'the context does not contain the anchor')
            continue
        if not whole_word(anchor, context):
            problems.add('warning', line, row, 'the anchor looks like part of a word in the context; the plugin links '
                                               'whole words only (fine when a tag separates the words on the page)')
        target_record, url, problem = resolve(site, objects, by_url, target)
        if problem:
            problems.add('error', line, row, problem)
            continue
        if target == key or norm_url(url) == norm_url(record.get('url')):
            problems.add('error', line, row, 'a post cannot link to itself')
            continue
        if target_record and record.get('lang') and target_record.get('lang') \
                and record['lang'] != target_record['lang']:
            problems.add('error', line, row, f"the post is in {record['lang']}, the target in "
                                             f"{target_record['lang']}: link a page of the same language")
            continue
        pair = (key, action, norm_url(url))
        if pair in seen:
            problems.add('error', line, row, 'the same post and target twice')
            continue
        seen.add(pair)
        if action == 'add':
            adds[key] += 1
            if adds[key] > spec.LINKS_MAX_PER_POST:
                problems.add('error', line, row, f'at most {spec.LINKS_MAX_PER_POST} new links per post in one file')
                continue
        text = B.nested(record, 'content', 'text')
        if text is None:
            problems.add('warning', line, row, 'context not checked: the bundle has no text (export with --content)')
        else:
            found = squeeze(text).count(squeeze(context))
            cut = len(text) >= TEXT_LIMIT
            if found == 0 and cut:
                problems.add('warning', line, row, 'the context is not in the first 20,000 characters of the text '
                                                   '(content.text is cut there): the plugin checks the whole post')
            elif found == 0:
                problems.add('error', line, row, "the context is not in the post's text (copy it from content.text)")
            elif found > 1:
                problems.add('error', line, row, 'the context occurs more than once in the post: make it longer')
            elif cut:
                problems.add('warning', line, row, 'the text is cut at 20,000 characters: the context may occur again '
                                                   'later (the plugin refuses an ambiguous context)')
        already = target in linked[key] or norm_url(url) in linked[key]
        if action == 'add' and already:
            problems.add('warning', line, row, 'the post already links to this target (the plugin skips the row)')
        if action == 'remove' and not already and site.has('links/links.csv'):
            problems.add('warning', line, row, 'the Links index has no such link in this post')
        if target_record and B.nested(target_record, 'effective', 'indexable') is False:
            problems.add('warning', line, row, 'the target is noindex')
        if not (row.get('reason') or '').strip():
            problems.add('warning', line, row, 'no reason given')
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=['check'])
    parser.add_argument('links')
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--site', help='blog_id in a network bundle')
    args = parser.parse_args(argv)
    site = C.pick_site(args.bundle, args.site)
    with open(args.links, encoding='utf-8-sig', newline='') as handle:
        reader = csv.DictReader(handle)
        header, rows = reader.fieldnames or [], list(reader)
    problems = check_rows(site, header, rows)
    for level, line, obj, action, message in problems.items:
        print(f'{level.upper():7} line {line:<4} {obj:12} {action:7} {message}', file=sys.stderr)
    print(f'{len(rows)} rows, {len(problems.errors)} error(s), '
          f'{len(problems.items) - len(problems.errors)} warning(s)', file=sys.stderr)
    return 1 if problems.errors else 0


if __name__ == '__main__':
    sys.exit(main())
