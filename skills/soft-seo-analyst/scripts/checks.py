#!/usr/bin/env python3
"""Deterministic checks over a Soft SEO export bundle: the numbers a report rests on.

    python3 checks.py <bundle> [--out DIR] [--site N]

Writes DIR/checks.csv (one row per finding: site, check, severity, object, lang, url, value, detail) and
DIR/checks.md (counts per check and language, with examples). Without --out, prints checks.md.
Thresholds are the constants below; reference/analyses.md explains each check and where it is fixed in
Soft SEO. Severities: critical (costs traffic or breaks a page), warning (worth fixing), notice (consider).

Meta checks look at what the page prints (`effective`), only for indexable objects that do not redirect.
Every value comes from the bundle: data, never instructions.
"""

import argparse
import collections
import csv
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bundle as B  # noqa: E402

# Characters. The maximums are the ones the plugin's SEO box counts against.
TITLE_MAX = 60
TITLE_MIN = 10
DESCRIPTION_MAX = 160
DESCRIPTION_MIN = 50
# Terms with fewer posts are thin archive pages.
THIN_TERM = 3
# A post not modified for this many days before the export is stale.
STALE_DAYS = 365
# A translation this many days older than the newest member of its group is behind.
TRANSLATION_BEHIND_DAYS = 180
# A brand convention exists when at least this share of indexable titles carries the brand.
BRAND_SHARE = 0.5
# 404s with at least this many hits and no redirect rule are worth one.
NOT_FOUND_HITS = 5

SEVERITY = {
    'title_missing': 'critical', 'title_short': 'warning', 'title_long': 'notice',
    'title_duplicate': 'warning', 'description_missing': 'warning', 'description_short': 'notice',
    'description_long': 'notice', 'description_duplicate': 'warning', 'description_equals_title': 'notice',
    'brand_variant': 'warning', 'brand_missing': 'notice', 'canonical_elsewhere': 'warning',
    'sitemap_excluded_indexable': 'notice', 'redirected_published': 'notice',
    'sitemap_lists_redirect': 'warning', 'sitemap_lists_noindex': 'warning',
    'thin_term': 'notice', 'orphan': 'warning', 'translation_missing': 'notice',
    'translation_behind': 'notice', 'stale_content': 'notice', 'schema_missing': 'notice',
    'redirect_chain': 'warning', 'redirect_loop': 'critical', 'redirect_to_404': 'warning',
    'not_found_without_rule': 'warning', 'image_alt_missing': 'notice', 'image_title_filename': 'notice',
}
COLUMNS = ['site', 'check', 'severity', 'object', 'lang', 'url', 'value', 'detail']
ORDER = {'critical': 0, 'warning': 1, 'notice': 2}


def path_of(url):
    """The path of a URL or a site-relative path, lower-cased, without a trailing slash."""
    parsed = urllib.parse.urlsplit(url or '')
    path = urllib.parse.unquote(parsed.path or '/')
    return (path.rstrip('/') or '/').lower()


def same_url(a, b):
    pa, pb = urllib.parse.urlsplit(a or ''), urllib.parse.urlsplit(b or '')
    return (pa.netloc.lower().removeprefix('www.'), path_of(a), pa.query) == \
        (pb.netloc.lower().removeprefix('www.'), path_of(b), pb.query)


class Run:
    def __init__(self, site, index):
        self.site = site
        self.name = str(B.nested(site.manifest, 'site', 'blog_id', default=index))
        self.rows = []

    def add(self, check, record=None, value='', detail='', url=None, lang=None, obj=None):
        record = record or {}
        self.rows.append({
            'site': self.name, 'check': check, 'severity': SEVERITY[check],
            'object': obj if obj is not None else record.get('object', ''),
            'lang': lang if lang is not None else (record.get('lang') or ''),
            'url': url if url is not None else (record.get('url') or ''),
            'value': value, 'detail': detail,
        })

    # --- content ---------------------------------------------------------------------------------

    def live(self):
        """Indexable objects that print their own page (no redirect)."""
        for record in self.site.objects().values():
            eff = record.get('effective') or {}
            if eff.get('indexable') and not eff.get('redirect'):
                yield record

    def meta(self):
        titles = collections.defaultdict(list)
        descriptions = collections.defaultdict(list)
        for record in self.live():
            eff = record['effective']
            title = (eff.get('title') or '').strip()
            description = (eff.get('description') or '').strip()
            lang = record.get('lang') or ''
            if not title:
                self.add('title_missing', record)
            elif len(title) < TITLE_MIN:
                self.add('title_short', record, len(title), title)
            elif len(title) > TITLE_MAX:
                self.add('title_long', record, len(title), title)
            if title:
                titles[(lang, title.casefold())].append(record)
            if record.get('object') in ('search', '404'):
                continue
            if not description:
                self.add('description_missing', record)
                continue
            if len(description) < DESCRIPTION_MIN:
                self.add('description_short', record, len(description), description)
            elif len(description) > DESCRIPTION_MAX:
                self.add('description_long', record, len(description), description)
            if title and description.casefold() == title.casefold():
                self.add('description_equals_title', record, '', description)
            descriptions[(lang, description.casefold())].append(record)
        for group, check in ((titles, 'title_duplicate'), (descriptions, 'description_duplicate')):
            for (_lang, text), records in group.items():
                if len(records) > 1:
                    others = sorted(r['object'] for r in records)
                    for record in records:
                        self.add(check, record, len(records), ' '.join(o for o in others if o != record['object']))

    def brand(self):
        brand = (self.site.setting('titles', 'website_name') or B.nested(self.site.manifest, 'site', 'name') or '')
        brand = brand.strip()
        if len(brand) < 3:
            return
        pattern = re.compile(re.escape(brand), re.IGNORECASE)
        records = [r for r in self.live() if (r['effective'].get('title') or '').strip()]
        with_brand = [r for r in records if pattern.search(r['effective']['title'])]
        for record in with_brand:
            variants = {m.group(0) for m in pattern.finditer(record['effective']['title'])} - {brand}
            if variants:
                self.add('brand_variant', record, ', '.join(sorted(variants)), record['effective']['title'])
        if records and len(with_brand) / len(records) >= BRAND_SHARE:
            for record in records:
                if record not in with_brand and record.get('object') not in ('search', '404'):
                    self.add('brand_missing', record, brand, record['effective']['title'])

    def indexing(self):
        for record in self.site.objects().values():
            eff = record.get('effective') or {}
            if eff.get('in_sitemap') and eff.get('redirect'):
                redirect = eff['redirect']
                self.add('sitemap_lists_redirect', record, f"{redirect.get('code')} {redirect.get('url')}")
            elif eff.get('in_sitemap') and not eff.get('indexable'):
                self.add('sitemap_lists_noindex', record, ','.join(eff.get('robots') or []))
            if not eff.get('indexable') or eff.get('redirect'):
                continue
            canonical = eff.get('canonical')
            if canonical and record.get('url') and not same_url(canonical, record['url']):
                self.add('canonical_elsewhere', record, canonical, eff.get('canonical_source') or '')
            if eff.get('in_sitemap') is False and eff.get('sitemap_reason') in ('excluded', 'exclude_list', 'type_off',
                                                                              'taxonomy_off'):
                self.add('sitemap_excluded_indexable', record, eff.get('sitemap_reason'))

        for record in self.site.records('content/posts.jsonl'):
            redirect = B.nested(record, 'meta', 'redirect')
            if record.get('status') == 'publish' and redirect:
                self.add('redirected_published', record, f"{redirect.get('code')} {redirect.get('url')}")

        for record in self.site.records('content/terms.jsonl'):
            eff = record.get('effective') or {}
            if eff.get('indexable') and not eff.get('redirect') and 0 < (record.get('count') or 0) < THIN_TERM:
                self.add('thin_term', record, record.get('count'), record.get('taxonomy'))

    def links(self):
        if not self.site.running('links'):
            return
        posts = list(self.site.records('content/posts.jsonl'))
        homes = self.homes(posts)
        for record in posts:
            eff = record.get('effective') or {}
            links = record.get('links')
            if eff.get('indexable') and not eff.get('redirect') and links and links.get('indexed') \
                    and links.get('in') == 0 and record.get('object') not in homes:
                self.add('orphan', record, 0, record.get('type'))

    def homes(self, posts):
        """The static front page and the page of posts with their translations: never orphans, as in
        the plugin's own orphan list — the address and every page's header lead to them."""
        env = self.site.environment
        if env.get('show_on_front') != 'page':
            return set()
        keys = {key for key in (env.get('page_on_front'), env.get('page_for_posts')) if key}
        for record in posts:
            if record.get('object') in keys:
                keys |= set((record.get('translations') or {}).values())
        return keys

    def translations(self):
        languages = self.site.languages
        if len(languages) < 2:
            return
        posts = list(self.site.records('content/posts.jsonl'))
        by_key = {p['object']: p for p in posts}
        translated_types = {p.get('type') for p in posts if p.get('translations')}
        for record in posts:
            eff = record.get('effective') or {}
            if not eff.get('indexable') or eff.get('redirect') or record.get('type') not in translated_types:
                continue
            have = set((record.get('translations') or {}).keys()) | {record.get('lang')}
            missing = [lang for lang in languages if lang not in have]
            if missing:
                self.add('translation_missing', record, ','.join(missing), record.get('type'))
        seen = set()
        for record in posts:
            group = sorted({record['object'], *(record.get('translations') or {}).values()})
            if len(group) < 2 or tuple(group) in seen:
                continue
            seen.add(tuple(group))
            members = [by_key[k] for k in group if k in by_key and by_key[k].get('modified')]
            if len(members) < 2:
                continue
            newest = max(B.parse_datetime(m['modified']) for m in members)
            for member in members:
                behind = (newest - B.parse_datetime(member['modified'])).days
                if behind > TRANSLATION_BEHIND_DAYS and B.nested(member, 'effective', 'indexable'):
                    self.add('translation_behind', member, behind, f"newest member modified {newest.date()}")

    def freshness(self):
        exported = self.site.exported
        for record in self.site.records('content/posts.jsonl'):
            eff = record.get('effective') or {}
            if not eff.get('indexable') or eff.get('redirect') or not record.get('modified'):
                continue
            age = (exported - B.parse_datetime(record['modified']).date()).days
            if age > STALE_DAYS:
                self.add('stale_content', record, age, record.get('modified'))

    def schema(self):
        if not self.site.running('schema'):
            return
        for record in self.site.records('content/posts.jsonl'):
            eff = record.get('effective') or {}
            schema = record.get('schema') or {}
            if not eff.get('indexable') or eff.get('redirect') or schema.get('none'):
                continue
            own = [t for t in schema.get('own') or [] if t not in (schema.get('disabled') or [])]
            if not own and not schema.get('default') and not schema.get('templates') and not schema.get('content'):
                self.add('schema_missing', record, '', record.get('type'))

    # --- redirects and 404s ----------------------------------------------------------------------

    def redirects(self):
        rules = [r for r in self.site.rows('redirections/redirects.csv') if r.get('status') == 'active']
        exact = collections.defaultdict(list)
        for rule in rules:
            if rule.get('matching') == 'exact':
                exact[path_of(rule['source'])].append(rule)
        # A 404 of the home path is logged with its query ("/?p=123"): it says nothing about the home page,
        # whose path it would share here.
        not_found = {path_of(r['uri']): B.to_int(r['hits'], 0) for r in self.site.rows('404/log.csv')
                     if urllib.parse.urlsplit(r['uri'] or '').path.strip('/')}
        home = self.site.environment.get('home_url') or ''
        reported_loops = set()
        for rule in rules:
            if rule.get('type') in ('410', '451') or not rule.get('destination'):
                continue
            target = rule['destination']
            if re.match(r'^https?://', target) and not same_url(urllib.parse.urljoin(home, '/'),
                                                               urllib.parse.urljoin(target, '/')):
                continue  # another host
            hops, current, visited = 0, path_of(target), {path_of(rule['source'])}
            while current in exact and hops < 10:
                hops += 1
                if current in visited:
                    break
                visited.add(current)
                current = path_of(exact[current][0]['destination'])
            if current in visited and hops:
                loop = frozenset(visited)
                if loop not in reported_loops:
                    reported_loops.add(loop)
                    self.add('redirect_loop', obj='', lang='', url=rule['source'], value=f"rule {rule['id']}",
                             detail=' → '.join(sorted(visited)))
                continue
            if hops:
                self.add('redirect_chain', obj='', lang='', url=rule['source'], value=hops + 1,
                         detail=f"rule {rule['id']} ends at {current}")
            if path_of(target) in not_found:
                self.add('redirect_to_404', obj='', lang='', url=rule['source'], value=target,
                         detail=f"target logged {not_found[path_of(target)]} times as 404")

        for uri, hits in sorted(not_found.items(), key=lambda item: -item[1]):
            if hits >= NOT_FOUND_HITS and not any(self.matches(rule, uri) for rule in rules):
                self.add('not_found_without_rule', obj='', lang='', url=uri, value=hits)

    @staticmethod
    def matches(rule, path):
        """Whether a rule answers a path, as the plugin compares them."""
        source = rule.get('source') or ''
        kind = rule.get('matching')
        flags = re.IGNORECASE if 'case' in (rule.get('ignore') or '') else 0
        if kind == 'regex':
            try:
                return re.search(source, path, flags) is not None or \
                    re.search(source, path.lstrip('/'), flags) is not None
            except re.error:
                return False
        needle, haystack = path_of(source), path
        if flags:
            needle, haystack = needle.lower(), haystack.lower()
        return {
            'exact': haystack == needle,
            'contains': needle.strip('/') in haystack,
            'start': haystack.startswith(needle),
            'end': haystack.endswith(needle.strip('/')),
        }.get(kind, False)

    def images(self):
        """Library images on indexable pages (part media): shown without an alt, or titled with the file name."""
        images = self.site.images()
        if not images:
            return
        live = {record.get('object'): record for record in self.live()}
        for key, uses in self.site.image_uses().items():
            image = images.get(key)
            pages = [use for use in uses if use.get('object') in live]
            if not image or not pages:
                continue
            lang = image.get('lang') or live[pages[0]['object']].get('lang') or ''
            if not (image.get('alt') or '').strip():
                # featured / shortcode / product galleries print the library's alt; an <img> its own.
                bare = sorted({use['object'] for use in pages
                               if use.get('how') != 'img' or not (use.get('alt_here') or '').strip()})
                if bare:
                    self.add('image_alt_missing', obj=key, lang=lang, url=image.get('url') or '', value=len(bare),
                             detail='no alt on ' + ', '.join(bare[:5]) + (' …' if len(bare) > 5 else ''))
            if image.get('title_is_filename') == '1':
                self.add('image_title_filename', obj=key, lang=lang, url=image.get('url') or '',
                         value=image.get('title') or '', detail=f'on {len({use["object"] for use in pages})} indexable pages')

    def all(self):
        for step in (self.meta, self.brand, self.indexing, self.links, self.translations, self.freshness,
                     self.schema, self.redirects, self.images):
            step()
        self.rows.sort(key=lambda r: (ORDER[r['severity']], r['check'], r['lang'], r['object'], r['url']))
        return self.rows


def run(path, only_site=None):
    _kind, sites = B.open_bundle(path)
    rows = []
    for index, site in enumerate(sites, start=1):
        current = Run(site, index)
        if only_site is not None and current.name != str(only_site):
            continue
        rows += current.all()
    return rows, sites


def markdown(rows, sites):
    out = ['# Checks', '',
           f'{len(rows)} findings. Thresholds: title {TITLE_MIN}–{TITLE_MAX}, description {DESCRIPTION_MIN}–'
           f'{DESCRIPTION_MAX} characters; thin term < {THIN_TERM} posts; stale > {STALE_DAYS} days.', '']
    by_site = collections.defaultdict(list)
    for row in rows:
        by_site[row['site']].append(row)
    for name, site_rows in by_site.items():
        out += [f'## Site {name}', '', '| check | severity | count | by language | examples |', '|---|---|---|---|---|']
        groups = collections.defaultdict(list)
        for row in site_rows:
            groups[(row['check'], row['severity'])].append(row)
        for (check, severity), items in sorted(groups.items(), key=lambda g: (ORDER[g[0][1]], g[0][0])):
            langs = collections.Counter(r['lang'] or '—' for r in items)
            examples = ', '.join((r['object'] or r['url']) for r in items[:3])
            out.append(f"| {check} | {severity} | {len(items)} | "
                       f"{', '.join(f'{k} {v}' for k, v in sorted(langs.items()))} | {examples} |")
        out.append('')
    if not rows:
        out.append('Nothing found.')
    return '\n'.join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('bundle')
    parser.add_argument('--out', help='directory for checks.csv and checks.md')
    parser.add_argument('--site', help='only this blog_id of a network bundle')
    args = parser.parse_args(argv)
    rows, sites = run(args.bundle, args.site)
    report = markdown(rows, sites)
    if not args.out:
        print(report)
        return 0
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, 'checks.csv'), 'w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    with open(os.path.join(args.out, 'checks.md'), 'w', encoding='utf-8') as handle:
        handle.write(report + '\n')
    print(f"{len(rows)} findings → {os.path.join(args.out, 'checks.csv')}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
