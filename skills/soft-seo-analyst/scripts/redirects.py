#!/usr/bin/env python3
"""Check a redirects.csv for Soft SEO's Redirections import against the bundle it was made from.

    python3 redirects.py check <redirects.csv> --bundle <bundle> [--site N]

Columns (reference/deliverables.md -> Redirects): id, source, matching, destination, type, category, status, ignore
-- the format of redirections/redirects.csv in the bundle and of Redirections -> Import & export.

It mirrors what the plugin's import does, so nothing is skipped or changed silently on the site:
- an invalid matching / type / status would become exact / 301 / active there: refused here;
- an exact source that some rule already has is skipped there (unless a DELETE row for it comes first);
- a source on another host, or the home page, is refused there; a 301 / 302 / 307 without a destination too;
- a rule whose destination is its own source is refused there (a loop);
- the columns may be separated by commas, semicolons or tabs, and the apostrophe the export puts before a value
  that starts with = + - @ is dropped, as the import does.

And what the import cannot see, from the bundle: chains (the destination redirects again -- another rule of the
file, a rule on the site, an SEO-box redirect, a checked link), loops through several rules, destinations that are
noindex, unpublished, canonicalized elsewhere, broken or not found, exact sources that are published pages, pattern
sources that catch published pages. It also counts the 404s the file answers (404/log.csv).

No network: what the bundle does not hold (a theme's redirects, files) is not checked -- say so in the report.
"""

import argparse
import collections
import csv
import html
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bundle as B  # noqa: E402
import changes as C  # noqa: E402
import spec  # noqa: E402

COLUMNS = list(spec.CSV_FILES['redirections/redirects.csv'])
MATCHING = spec.ENUMS['matching']
CODES = spec.ENUMS['redirect_code']
GONE = ('410', '451')
STATUSES = spec.ENUMS['redirect_status']
HOPS = 10
FILE_EXT = re.compile(r'\.[a-z0-9]{2,5}$', re.I)


def plain(row):
    """A row without the apostrophe the export puts before = + - @ (a spreadsheet would run a formula)."""
    return {k: v[1:] if isinstance(v, str) and re.match(r"'[=+\-@]", v) else v for k, v in row.items()}


def read(path):
    """(header, rows) of a redirects.csv, the delimiter taken from the header row, as the import does."""
    with open(path, encoding='utf-8-sig', newline='') as handle:
        first = handle.readline()
        handle.seek(0)
        reader = csv.DictReader(handle, delimiter=max((',', ';', '\t'), key=first.count))
        header = [h.strip().lower() for h in reader.fieldnames or []]
        return header, [plain({(k or '').strip().lower(): v for k, v in row.items()}) for row in reader]


def bare_host(host):
    return re.sub(r'^www\.', '', (host or '').lower().split(':')[0])


class Site:
    """The site's addresses and what redirects on it, from the bundle."""

    def __init__(self, site):
        self.site = site
        home = B.nested(site.manifest, 'site', 'home', default='') or ''
        parts = urllib.parse.urlsplit(home)
        self.home = home
        self.host = bare_host(parts.netloc)
        self.home_path = parts.path.strip('/')
        self.objects = {}
        for record in site.objects().values():
            if record.get('url'):
                self.objects.setdefault(self.key(urllib.parse.urlsplit(record['url']).path), record)
        self.rules = [plain(rule) for rule in site.rows('redirections/redirects.csv') or []]
        self.status = {}
        for row in site.rows('links/status.csv') or []:
            if B.to_bool(row.get('internal')):
                self.status[self.key(urllib.parse.urlsplit(row.get('url', '')).path)] = row
        self.log = collections.Counter()
        for row in site.rows('404/log.csv') or []:
            self.log[self.key(urllib.parse.urlsplit(row.get('uri', '')).path)] += B.to_int(row.get('hits'), 0) or 0

    def path(self, path):
        """As the plugin stores a path (Url::path()): decoded, no outer slashes, home folder removed."""
        path = urllib.parse.unquote(path or '').strip('/')
        if self.home_path and (path == self.home_path or path.startswith(self.home_path + '/')):
            path = path[len(self.home_path):].lstrip('/')
        return path

    def key(self, path):
        """The lookup key: the plugin compares exact sources lowercased."""
        return self.path(path).lower()

    def own(self, url):
        return bare_host(urllib.parse.urlsplit(url).netloc) == self.host

    def source(self, raw):
        """(stored form, problem) of an exact source, as Url::source() does it."""
        value = html.unescape((raw or '').strip())
        parts = urllib.parse.urlsplit(value)
        if parts.netloc and not self.own(value):
            return None, 'the source is on another host: the import refuses it (only this site\'s own paths)'
        path = self.path(parts.path)
        stored = path + ('?' + parts.query if parts.query else '')
        if not stored:
            return None, 'the source is the home page: the import refuses it'
        return stored, ''

    def destination(self, raw):
        """(own key or None for another site, absolute URL, problem)."""
        value = (raw or '').strip()
        if re.match(r'^[a-z][a-z0-9+.-]*:', value, re.I) and not re.match(r'^https?://', value, re.I):
            return None, '', 'the destination must be a path of this site or an http(s) URL'
        url = value if re.match(r'^https?://', value, re.I) else urllib.parse.urljoin(self.home, value.lstrip('/'))
        if not self.own(url):
            return None, url, ''
        return self.key(urllib.parse.urlsplit(url).path), url, ''


def pattern_hits(matching, pattern, ignore_case, path):
    """Whether a pattern source catches a stored-form path (Matcher::compare())."""
    if matching == 'regex':
        try:
            return re.search(pattern, path, re.I if ignore_case else 0) is not None
        except re.error:
            return False
    pattern = pattern.strip('/') if matching in ('exact', 'start', 'contains') else pattern.rstrip('/')
    if ignore_case:
        pattern, path = pattern.lower(), path.lower()
    if not pattern:
        return False
    return {'exact': path == pattern, 'contains': pattern in path, 'start': path.startswith(pattern),
            'end': path.endswith(pattern)}.get(matching, False)


def check_rows(site, header, rows):
    problems = C.Problems()
    stats = {'rows': len(rows), 'log_rows': 0, 'log_hits': 0}
    missing = [c for c in ('source', 'destination') if c not in header]
    if missing:
        problems.add('error', 1, {}, f'columns missing: {missing} (the import needs source and destination)')
        return problems, stats
    absent = [c for c in COLUMNS if c not in header]
    if absent:
        problems.add('warning', 1, {}, f'columns {absent} missing: their defaults apply (exact, 301, active)')
    s = Site(site)

    def add(level, line, row, message):
        problems.add(level, line, {'object': (row.get('source') or '').strip()[:60], 'field': ''}, message)

    # Rules on the site: exact sources (lowercase stored form) and pattern rules.
    existing = {}
    patterns = []
    for rule in s.rules:
        matching = rule.get('matching') or 'exact'
        if matching == 'exact':
            stored, _problem = s.source(rule.get('source', ''))
            if stored is not None:
                existing[stored.lower()] = rule
        elif rule.get('status') == 'active':
            patterns.append(rule)
    rule_ids = {str(rule.get('id')) for rule in s.rules if rule.get('id')}

    # First pass: every row in its group (rows sharing an id are one rule; the first row decides).
    groups = collections.OrderedDict()
    for line, row in enumerate(rows, start=2):
        ident = (row.get('id') or '').strip()
        groups.setdefault(f'id:{ident}' if ident else f'line:{line}', []).append((line, row))

    deleted = set()
    planned = {}      # lowercase stored source -> (line, destination raw, type) of this file's exact rules
    file_patterns = []
    seen = {}
    checked = []      # (line, row, stored, matching, type, dest_key, dest_url, ignore)
    for key, members in groups.items():
        first_line, first = members[0]
        destination = (first.get('destination') or '').strip()
        code = (first.get('type') or '').strip() or '301'
        status = (first.get('status') or '').strip() or 'active'
        if key.startswith('id:') and key[3:] in rule_ids:
            add('warning', first_line, first, f'id {key[3:]} is a rule on the site: an id only groups the rows of '
                                              'this file, it never updates a rule (to change one, DELETE its source first)')
        for line, row in members[1:]:
            other = ((row.get('destination') or '').strip(), (row.get('type') or '').strip() or '301')
            if other != (destination, code) and any(other):
                add('warning', line, row, f'destination and type come from the first row of id {key[3:]} '
                                          f'(line {first_line}): this row\'s are ignored')
        for line, row in members:
            matching = (row.get('matching') or '').strip() or 'exact'
            raw = (row.get('source') or '').strip()
            ignore = (row.get('ignore') or '').strip().lower()
            before = len(problems.errors)
            if matching not in MATCHING:
                add('error', line, row, f'matching must be one of {MATCHING} (the import would make it exact)')
                continue
            if ignore not in ('', 'case'):
                add('error', line, row, 'ignore is "case" or empty')
            if line == first_line:
                if code not in CODES:
                    add('error', line, row, f'type must be one of {CODES} (the import would make it 301)')
                if status not in STATUSES:
                    add('error', line, row, f'status must be one of {STATUSES} (the import would make it active)')
            if not raw:
                add('error', line, row, 'empty source')
                continue
            stored = raw
            if matching == 'exact':
                stored, problem = s.source(raw)
                if problem:
                    add('error', line, row, problem)
                    continue
            elif matching == 'regex':
                try:
                    re.compile(raw)
                except re.error as error:
                    add('warning', line, row, f'Python cannot compile this regex ({error}); the plugin checks it '
                                              'with PCRE on import and most likely refuses it')
                    continue
            elif not raw.strip('/'):
                add('error', line, row, f'a {matching} source of only slashes catches every page')
                continue
            if destination.upper() == 'DELETE':
                if matching != 'exact':
                    add('error', line, row, 'DELETE removes rules by an exact source only')
                elif stored.lower() not in existing:
                    add('warning', line, row, 'no rule on the site has this source: the DELETE row does nothing')
                else:
                    deleted.add(stored.lower())
                continue
            lower = stored.lower() if matching == 'exact' else f'{matching}|{stored}'
            if lower in seen:
                add('error', line, row, f'the same source as line {seen[lower]}: the import skips the second one')
                continue
            seen[lower] = line
            if matching == 'exact' and lower in existing and lower not in deleted:
                rule = existing[lower]
                add('warning', line, row, f'rule {rule.get("id")} on the site already has this source '
                                          f'(-> {rule.get("destination") or rule.get("type")}): the import skips '
                                          'the row; put a DELETE row for it first to replace it')
                continue
            dest_key, dest_url = None, ''
            if code in GONE:
                if destination:
                    add('warning', line, row, f'a {code} has no destination: "{destination}" is ignored')
            elif not destination:
                add('error', line, row, f'a {code} needs a destination')
            else:
                dest_key, dest_url, problem = s.destination(destination)
                if problem:
                    add('error', line, row, problem)
                elif matching == 'exact' and dest_key is not None:
                    query = urllib.parse.urlsplit(dest_url).query
                    if (dest_key + ('?' + query if query else '')).rstrip('/') == stored.lower().rstrip('/'):
                        add('error', line, row, 'the destination is the source itself: the import refuses the loop')
            if len(problems.errors) > before:
                continue
            if matching == 'exact':
                planned[lower] = (line, destination, code)
            else:
                file_patterns.append((line, matching, stored, ignore == 'case'))
            checked.append((line, row, stored, matching, code, dest_key, dest_url, ignore == 'case'))

    # What redirects once this file is imported: exact sources without a query (one with a query redirects only
    # that query) -> (destination, origin, type).
    redirects = {}
    for lower, rule in existing.items():
        if lower not in deleted and rule.get('status') == 'active' and '?' not in lower:
            redirects[lower] = (rule.get('destination') or '', f'rule {rule.get("id")} on the site', rule.get('type'))
    for lower, (line, destination, code) in planned.items():
        if '?' not in lower:
            redirects.setdefault(lower, (destination, f'line {line} of this file', code))
    for key, record in s.objects.items():
        redirect = B.nested(record, 'effective', 'redirect')
        if redirect:
            redirects.setdefault(key, (redirect.get('url') or '', f'{record.get("object")} (its own redirect)',
                                       str(redirect.get('code') or '')))
    for key, row in s.status.items():
        if row.get('state') == 'redirect' and row.get('final_url'):
            redirects.setdefault(key, (row['final_url'], 'the Links check', ''))

    def caught(key):
        """A pattern rule (site or file) that catches the stored-form path, or None."""
        for rule in patterns:
            if pattern_hits(rule.get('matching'), rule.get('source', '').strip(), rule.get('ignore') == 'case', key):
                return f'pattern rule {rule.get("id")} on the site ({rule.get("matching")} {rule.get("source")})'
        for line, matching, pattern, ignore in file_patterns:
            if pattern_hits(matching, pattern, ignore, key):
                return f'the {matching} source of line {line}'
        return None

    for line, row, stored, matching, code, dest_key, dest_url, ignore in checked:
        if matching == 'exact':
            source_key = stored.lower().split('?')[0]
            hits = s.log.get(source_key, 0)
            if hits:
                stats['log_rows'] += 1
                stats['log_hits'] += hits
            record = s.objects.get(source_key)
            if record and record.get('status', 'publish') == 'publish' and not B.nested(record, 'effective', 'redirect'):
                add('warning', line, row, f'{record.get("object")} is published at this address: the redirect hides '
                                          'it (fine for a merge -- then unpublish or noindex it too)')
        else:
            caught_pages = [r.get('object') for k, r in s.objects.items()
                            if r.get('status', 'publish') == 'publish' and pattern_hits(matching, stored, ignore, k)]
            if caught_pages:
                add('warning', line, row, f'this {matching} source catches {len(caught_pages)} published page(s), '
                                          f'e.g. {", ".join(caught_pages[:3])}')
        if dest_key is None or '$' in (row.get('destination') or ''):
            continue
        # Follow the destination through everything that redirects.
        hop, path, visited = dest_key, [], set()
        loop, final = False, ''
        while hop in redirects and hop not in visited and len(path) < HOPS:
            visited.add(hop)
            target, origin, hop_code = redirects[hop]
            path.append(origin)
            final = target if hop_code not in GONE else f'{hop_code} (gone)'
            if hop_code in GONE or not target:
                break
            nxt, _url, _p = s.destination(target)
            if nxt is None:
                break
            if matching == 'exact' and nxt == stored.lower().split('?')[0]:
                loop = True
                break
            hop = nxt
        if loop:
            add('error', line, row, 'a loop: the destination redirects back here (' + ' -> '.join(path) + ')')
            continue
        if path:
            add('error', line, row, f'a chain: the destination redirects again ({" -> ".join(path)}); point this '
                                    f'rule at the final address{": " + final if final else ""}')
            continue
        by_pattern = caught(dest_key)
        if by_pattern:
            add('error', line, row, f'the destination is caught by {by_pattern}: a chain or a loop')
            continue
        record = s.objects.get(dest_key)
        if record:
            effective = record.get('effective') or {}
            if record.get('status', 'publish') != 'publish':
                add('warning', line, row, f'the destination {record.get("object")} is not published')
            if effective.get('indexable') is False:
                add('warning', line, row, f'the destination {record.get("object")} is noindex')
            canonical = effective.get('canonical')
            if canonical and s.own(canonical) and s.key(urllib.parse.urlsplit(canonical).path) != dest_key:
                add('warning', line, row, f'the destination\'s canonical is {canonical}: point the rule there')
            continue
        state = s.status.get(dest_key)
        if state and state.get('state') == 'broken':
            add('error', line, row, f'the destination is broken (HTTP {state.get("http_status") or "?"}, '
                                    f'{state.get("reason") or "Links check"})')
        elif dest_key in s.log:
            add('warning', line, row, 'the destination is in the 404 log')
        elif dest_key and not FILE_EXT.search(dest_key) and not state:
            add('warning', line, row, 'the destination is not among the bundle\'s pages: check that it opens')
    return problems, stats


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=['check'])
    parser.add_argument('redirects')
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--site', help='blog_id in a network bundle')
    args = parser.parse_args(argv)
    site = C.pick_site(args.bundle, args.site)
    if not site.has('redirections/redirects.csv'):
        print('WARNING the bundle has no redirections/redirects.csv (module off or not exported): rules already on '
              'the site are not checked', file=sys.stderr)
    header, rows = read(args.redirects)
    problems, stats = check_rows(site, header, rows)
    for level, line, source, _field, message in sorted(problems.items, key=lambda item: item[1]):
        print(f'{level.upper():7} line {line:<4} {source}  {message}', file=sys.stderr)
    print(f'{stats["rows"]} rows, {len(problems.errors)} error(s), '
          f'{len(problems.items) - len(problems.errors)} warning(s); '
          f'{stats["log_rows"]} source(s) answer 404s in the log ({stats["log_hits"]} hits)', file=sys.stderr)
    return 1 if problems.errors else 0


if __name__ == '__main__':
    sys.exit(main())
