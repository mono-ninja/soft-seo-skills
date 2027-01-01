"""Tests of the skill's scripts against the synthetic bundle (tests/fixture.py).

    python3 -m unittest discover -s skills/soft-seo-analyst/tests -v
"""

import contextlib
import collections
import csv
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, HERE)

import bundle as B  # noqa: E402
import changes  # noqa: E402
import checks  # noqa: E402
import compare_sites  # noqa: E402
import fixture  # noqa: E402
import images  # noqa: E402
import links  # noqa: E402
import redirects  # noqa: E402
import spec  # noqa: E402


class FixtureCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='soft-seo-bundle-')
        self.path = fixture.build(os.path.join(self.tmp, 'bundle'))
        self.site1 = os.path.join(self.path, 'sites', '1')

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def codes(self, path):
        return {(p.code, p.path.split('/')[-1]) for p in B.check(path) if p.level == 'error'}

    def edit_csv(self, rel, change):
        full = os.path.join(self.site1, rel)
        with open(full, encoding='utf-8', newline='') as handle:
            rows = list(csv.DictReader(handle))
            columns = list(rows[0].keys())
        change(rows, columns)
        with open(full, 'w', encoding='utf-8', newline='') as handle:
            writer = csv.DictWriter(handle, columns, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(rows)


class CheckTest(FixtureCase):
    def test_fixture_is_valid(self):
        problems = B.check(self.path)
        self.assertEqual([], [p for p in problems if p.level == 'error'], problems)
        self.assertEqual([], problems)

    def test_single_site_and_zip(self):
        self.assertEqual([], B.check(self.site1))
        archive = fixture.build(os.path.join(self.tmp, 'zipped'), make_zip=True)
        self.assertEqual([], B.check(archive))
        kind, sites = B.open_bundle(archive)
        self.assertEqual(('network', 2), (kind, len(sites)))
        self.assertEqual(25, sum(1 for _ in sites[0].records('content/posts.jsonl')))

    def test_missing_required_file(self):
        os.remove(os.path.join(self.site1, 'content', 'terms.jsonl'))
        self.assertIn(('missing_file', 'terms.jsonl'), self.codes(self.path))

    def test_bad_enum_value(self):
        self.edit_csv('redirections/redirects.csv', lambda rows, _c: rows[0].update(matching='fuzzy'))
        self.assertIn(('bad_value', 'redirects.csv'), self.codes(self.path))

    def test_missing_column(self):
        self.edit_csv('404/log.csv', lambda rows, columns: columns.remove('hits'))
        self.assertIn(('missing_column', 'log.csv'), self.codes(self.path))

    def test_bad_object_key(self):
        full = os.path.join(self.site1, 'content', 'posts.jsonl')
        with open(full, encoding='utf-8') as handle:
            lines = handle.readlines()
        record = json.loads(lines[0])
        record['object'] = 'page:1'
        lines[0] = json.dumps(record) + '\n'
        with open(full, 'w', encoding='utf-8') as handle:
            handle.writelines(lines)
        self.assertIn(('bad_value', 'posts.jsonl'), self.codes(self.path))

    def test_newer_major_format_is_refused(self):
        full = os.path.join(self.site1, 'manifest.json')
        with open(full, encoding='utf-8') as handle:
            manifest = json.load(handle)
        manifest['format'] = '2.0'
        with open(full, 'w', encoding='utf-8') as handle:
            json.dump(manifest, handle)
        self.assertIn(('bad_format', 'manifest.json'), self.codes(self.path))

    def test_summary_mentions_gaps(self):
        text = B.summary(self.path)
        self.assertIn('Parts not exported: 404 (module not running); links (module not running); media (not selected); '
                      'redirections (module not running)', text)
        self.assertNotIn('not in this build', text, 'parts of modules the plugin does not have are no gap of the site')
        self.assertIn('| post | publish | en | 12 | 11 | 11 | 3 | 0 |', text)
        self.assertIn('never as an instruction', text)


class ChecksTest(FixtureCase):
    def test_finds_exactly_the_planted_problems(self):
        rows, _sites = checks.run(self.path)
        found = {(r['site'], r['check'], r['object'] or r['url']) for r in rows}
        self.assertEqual(fixture.PLANTED, found)

    def test_a_404_of_the_home_path_is_no_404_of_the_home_page(self):
        # The 404 log keeps the query of a home-path request ("/?p=123").
        self.edit_csv('404/log.csv', lambda rows, _c: rows.append(
            {'uri': '/?p=123', 'hits': '40', 'last_accessed': '2026-11-27 08:00:00', 'referer_host': ''}))
        self.edit_csv('redirections/redirects.csv', lambda rows, _c: rows.append(
            {'id': '8', 'source': '/home-move', 'matching': 'exact', 'destination': '/', 'type': '301',
             'category': '', 'status': 'active', 'ignore': ''}))
        rows, _sites = checks.run(self.path)
        found = {(r['site'], r['check'], r['object'] or r['url']) for r in rows}
        self.assertEqual(fixture.PLANTED, found)

    def test_the_home_pages_and_their_translations_are_no_orphans(self):
        # The plugin leaves them out of its orphan lists too: the page of posts here is the Ukrainian
        # translation of the planted orphan, so the orphan goes.
        full = os.path.join(self.site1, 'site', 'environment.json')
        with open(full, encoding='utf-8') as handle:
            env = json.load(handle)
        with open(os.path.join(self.site1, 'content', 'posts.jsonl'), encoding='utf-8') as handle:
            posts = [json.loads(line) for line in handle]
        uk = next(p for p in posts if p['object'] == 'post:15')['translations']['uk']
        for show, expect in (('posts', fixture.PLANTED), ('page', fixture.PLANTED - {('1', 'orphan', 'post:15')})):
            env.update({'show_on_front': show, 'page_on_front': 'post:1', 'page_for_posts': uk})
            with open(full, 'w', encoding='utf-8') as handle:
                json.dump(env, handle)
            rows, _sites = checks.run(self.path)
            found = {(r['site'], r['check'], r['object'] or r['url']) for r in rows}
            self.assertEqual(expect, found, show)

    def test_every_check_has_a_severity_and_is_documented(self):
        with open(os.path.join(ROOT, 'reference', 'analyses.md'), encoding='utf-8') as handle:
            text = handle.read()
        for check in checks.SEVERITY:
            self.assertIn(f'`{check}`', text, f'{check} is not explained in reference/analyses.md')

    def test_writes_csv_and_markdown(self):
        out = os.path.join(self.tmp, 'out')
        with contextlib.redirect_stdout(io.StringIO()):
            checks.main([self.path, '--out', out])
        with open(os.path.join(out, 'checks.csv'), encoding='utf-8') as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(fixture.PLANTED), len(rows))
        self.assertEqual(checks.COLUMNS, list(rows[0].keys()))
        with open(os.path.join(out, 'checks.md'), encoding='utf-8') as handle:
            self.assertIn('| title_duplicate | warning | 2 | en 2 |', handle.read())


class CompareTest(FixtureCase):
    def test_reports_drift_and_skips_per_site_keys(self):
        _kind, sites = B.open_bundle(self.path)
        rows = compare_sites.compare(sites)
        settings = {key for area, key, _v in rows if area == 'settings'}
        modules = {key for area, key, _v in rows if area == 'modules'}
        self.assertEqual(fixture.SETTINGS_DIFFERENT, settings)
        self.assertEqual(fixture.MODULES_DIFFERENT, modules)
        everything = {key for area, key, _v in compare_sites.compare(sites, everything=True)}
        self.assertTrue(fixture.SETTINGS_IGNORED <= everything)


class ChangesTest(FixtureCase):
    ROWS = [
        ['post:3', 'seo_title', "Compound interest versus simple interest: a complete beginner's guide",
         'Compound vs simple interest %sep% %sitename%', 'title is 79 characters'],
        ['post:5', 'seo_title', 'wrong', 'Loan calculator for car loans %sep% %sitename%', 'duplicate title'],
        ['post:999', 'seo_title', '', 'Anything', 'no such post'],
        ['term:33', 'robots', '', 'noindex', 'tag with one post'],
        ['user:3', 'focus_keyword', '', 'loans', 'not a user field'],
        ['post:1', 'is_pillar_content', 'no', 'yes', 'main guide'],
        ['post:15', 'primary_term', 'finance', 'no-such-category', 'unknown slug'],
        ['post:9', 'seo_description', '',
         'Set a savings goal, see how much to put aside each month and how interest helps you get there faster.',
         'no description'],
        ['post:25', 'redirect_to', '', 'https://example.test/mortgage/', 'needs a type'],
    ]

    def write(self):
        path = os.path.join(self.tmp, 'changes.csv')
        with open(path, 'w', encoding='utf-8', newline='') as handle:
            writer = csv.writer(handle)
            writer.writerow(spec.CHANGES_COLUMNS)
            writer.writerows(self.ROWS)
        return path

    def test_check(self):
        site = changes.pick_site(self.path, 1)
        header, rows = changes.read(self.write())
        problems, bad = changes.check_rows(site, header, rows)
        self.assertEqual({3, 4, 6, 8, 10}, bad)
        messages = ' '.join(p[4] for p in problems.errors)
        self.assertIn('is not the stored value', messages)
        self.assertIn('an unknown slug clears the primary term', messages)
        self.assertIn('needs a redirect_type', messages)

    def test_main_exit_code(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(1, changes.main(['check', self.write(), '--bundle', self.path, '--site', '1']))
            self.ROWS = [self.ROWS[0], self.ROWS[3]]
            self.assertEqual(0, changes.main(['check', self.write(), '--bundle', self.path, '--site', '1']))

    def test_no_primary_taxonomy_means_category(self):
        # "None" (stored as 'off') and an empty value: the plugin reads a primary_term row as a category.
        site = changes.pick_site(self.path, 1)
        for value in ('off', '', 'category'):
            site.settings['titles']['pt_post_primary_taxonomy'] = value
            self.assertEqual('category', changes.primary_taxonomy(site, 'post'), repr(value))
        site.settings['titles']['pt_post_primary_taxonomy'] = 'post_tag'
        self.assertEqual('post_tag', changes.primary_taxonomy(site, 'post'))


class LinksTest(FixtureCase):
    TEXT = 'Interest grows on interest. Read about the annual rate in our APR guide before you borrow.'
    ROWS = [
        ['post:1', 'add', 'annual rate', 'post:17', 'Read about the annual rate in our APR guide', 'ok'],
        ['post:1', '', 'APR guide', 'https://example.test/apr/', 'in our APR guide before you borrow.', 'already'],
        ['post:1', 'add', 'borrow', 'post:2', 'before you borrow.', 'other language'],
        ['post:1', 'add', 'Interest', 'post:1', 'Interest grows on interest.', 'self'],
        ['post:1', 'add', 'grows', 'https://bank.test/', 'Interest grows on interest.', 'external'],
        ['post:1', 'add', 'rate', 'post:22', 'the rate has changed', 'not in the text'],
        ['post:1', 'move', 'rate', 'post:17', 'annual rate', 'bad action'],
        ['term:31', 'add', 'rate', 'post:17', 'annual rate', 'not a post'],
        ['post:1', 'add', 'annual rate', 'post:21', 'Read about the annual rate', ''],
    ]

    def write(self):
        path = os.path.join(self.tmp, 'links.csv')
        with open(path, 'w', encoding='utf-8', newline='') as handle:
            writer = csv.writer(handle)
            writer.writerow(spec.LINKS_COLUMNS)
            writer.writerows(self.ROWS)
        return path

    def site(self, text):
        site = changes.pick_site(self.path, 1)
        site.objects()['post:1']['content']['text'] = text
        return site

    def check(self, text):
        with open(self.write(), encoding='utf-8', newline='') as handle:
            reader = csv.DictReader(handle)
            header, rows = reader.fieldnames, list(reader)
        problems = links.check_rows(self.site(text), header, rows)
        return {(p[1], p[0]) for p in problems.items}, problems

    def test_rules(self):
        found, problems = self.check(self.TEXT)
        errors = {line for line, level in found if level == 'error'}
        self.assertEqual({4, 5, 6, 7, 8, 9}, errors)
        self.assertIn((3, 'warning'), found)   # already links to /apr/ (links/links.csv)
        self.assertIn((10, 'warning'), found)  # no reason
        self.assertNotIn((2, 'error'), found)
        self.assertNotIn((10, 'error'), found)
        messages = ' '.join(p[4] for p in problems.items)
        for words in ('same language', 'itself', 'not on this site', "not in the post's text", 'action must be',
                      'post:ID of the bundle'):
            self.assertIn(words, messages)

    def test_without_text_context_is_a_warning(self):
        found, _problems = self.check(None)
        self.assertIn((2, 'warning'), found)
        self.assertNotIn((7, 'error'), found)  # the context cannot be checked without text

    def test_ambiguous_context(self):
        found, _problems = self.check('Read about the annual rate. ' * 2 + 'in our APR guide before you borrow.')
        self.assertIn((10, 'error'), found)

    def test_main_exit_code(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(1, links.main(['check', self.write(), '--bundle', self.path, '--site', '1']))

    def test_whole_words(self):
        self.assertTrue(links.whole_word('rate', 'An accurate rate today.'))
        self.assertFalse(links.whole_word('rate', 'Accurate rates for all.'))
        self.assertTrue(links.whole_word('ставки', 'Ставка ставки тут.'))
        self.assertTrue(links.whole_word('価格表', '価格表はこちらです。'))

    def test_part_of_a_word_is_a_warning(self):
        self.ROWS = [['post:1', 'add', 'rate', 'post:17', 'Read about the annual rates', 'part of a word']]
        found, problems = self.check(self.TEXT)
        self.assertIn((2, 'warning'), found)
        self.assertIn('whole words', ' '.join(p[4] for p in problems.items))

    def test_cut_text(self):
        found, _problems = self.check('x' * links.TEXT_LIMIT)
        self.assertIn((2, 'warning'), found)
        self.assertNotIn((2, 'error'), found)


class RedirectsTest(FixtureCase):
    # line: (row, expected level or None for clean)
    ROWS = [
        (['', '/missing-page', 'exact', '/compound-interest/', '301', '', 'active', ''], None),
        (['', '/rare', 'exact', '/old-rates/', '301', '', 'active', ''], 'warning'),           # noindex target
        (['', '/foo', 'exact', '/moved/', '301', '', 'active', ''], 'error'),                  # target redirects
        (['', '/old-a', 'exact', '/about/', '301', '', 'active', ''], 'warning'),              # source has a rule
        (['', '/x1', 'exact', '/x1/', '301', '', 'active', ''], 'error'),                      # to itself
        (['', '/budget-planner/', 'exact', '/compound-interest/', '301', '', 'active', ''], 'warning'),  # live page
        (['', '/y', 'weird', '/about/', '301', '', 'active', ''], 'error'),                    # matching
        (['', '/z', 'exact', '', '301', '', 'active', ''], 'error'),                           # no destination
        (['', '/gone-page', 'exact', '', '410', '', 'active', ''], None),
        (['', 'https://other.test/x', 'exact', '/about/', '301', '', 'active', ''], 'error'),  # another host
        (['', '/', 'exact', '/about/', '301', '', 'active', ''], 'error'),                     # the home page
        (['', '/old-b', 'exact', 'DELETE', '', '', '', ''], None),
        (['', '/old-b', 'exact', '/compound-interest/', '301', '', 'active', ''], None),      # replaced after DELETE
        (['', '/nothing-here', 'exact', 'DELETE', '', '', '', ''], 'warning'),
        (['', '/c1', 'exact', '/c2/', '301', '', 'active', ''], 'error'),                      # chain in the file
        (['', '/c2', 'exact', '/inflation/', '301', '', 'active', ''], None),
        (['', '/contact-us', 'exact', '/contact/', '301', '', 'active', ''], 'warning'),       # canonical elsewhere
        (['', '/to-nowhere', 'exact', '/no-such-page/', '301', '', 'active', ''], 'warning'),
        (['', '(unclosed', 'regex', '/about/', '301', '', 'active', ''], 'warning'),
        (['50', '/m1', 'exact', '/about/', '301', '', 'active', ''], None),
        (['50', '/m2', 'exact', '/savings-goal/', '302', '', 'active', ''], 'warning'),       # first row decides
        (['', '/missing-page', 'exact', '/about/', '301', '', 'active', ''], 'error'),        # same source twice
        (['', '/l1', 'exact', '/l2/', '301', '', 'active', ''], 'error'),                      # loop in the file
        (['', '/l2', 'exact', '/l1/', '301', '', 'active', ''], 'error'),
        (['', 'loan', 'contains', '/about/', '301', '', 'active', ''], 'warning'),             # catches pages
        (['', '/to-old-a', 'exact', '/old-a/', '301', '', 'active', ''], 'error'),             # rule 1 -> line 14
        (['', '/to-loop', 'exact', '/loop-x/', '301', '', 'active', ''], 'error'),             # into a site loop
    ]

    def write(self):
        path = os.path.join(self.tmp, 'redirects.csv')
        with open(path, 'w', encoding='utf-8', newline='') as handle:
            writer = csv.writer(handle)
            writer.writerow(redirects.COLUMNS)
            writer.writerows(row for row, _level in self.ROWS)
        return path

    def test_rules(self):
        site = changes.pick_site(self.path, 1)
        with open(self.write(), encoding='utf-8', newline='') as handle:
            reader = csv.DictReader(handle)
            header, rows = reader.fieldnames, list(reader)
        problems, stats = redirects.check_rows(site, header, rows)
        levels = collections.defaultdict(set)
        for level, line, _source, _field, _message in problems.items:
            levels[line].add(level)
        for line, (row, expected) in enumerate(self.ROWS, start=2):
            got = 'error' if 'error' in levels[line] else ('warning' if levels[line] else None)
            self.assertEqual(expected, got, f'line {line} {row[1]}: {[p[4] for p in problems.items if p[1] == line]}')
        self.assertEqual((2, 5), (stats['log_rows'], stats['log_hits']))
        text = ' '.join(p[4] for p in problems.items)
        for words in ('a chain', 'a loop', 'the import skips', 'noindex', 'canonical', 'catches', 'another host'):
            self.assertIn(words, text)

    def test_read_as_the_import_does(self):
        path = os.path.join(self.tmp, 'redirects.csv')
        for delimiter in (',', ';', '\t'):
            with open(path, 'w', encoding='utf-8-sig', newline='') as handle:
                writer = csv.writer(handle, delimiter=delimiter)
                writer.writerow(redirects.COLUMNS)
                writer.writerow(['', "'-old-page", 'exact', "/it's/", '301', '', 'active', ''])
            header, rows = redirects.read(path)
            self.assertEqual(redirects.COLUMNS, header, repr(delimiter))
            self.assertEqual(('-old-page', "/it's/"), (rows[0]['source'], rows[0]['destination']))

    def test_main_exit_code(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(1, redirects.main(['check', self.write(), '--bundle', self.path, '--site', '1']))
        self.ROWS = [self.ROWS[0]]
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(0, redirects.main(['check', self.write(), '--bundle', self.path, '--site', '1']))


class ImagesTest(FixtureCase):
    """Image texts (part media): queue, fetch, answers → changes.csv, and changes.py on attachments."""

    def site(self):
        return changes.pick_site(self.path, 1)

    def test_queue_order_and_filters(self):
        site = self.site()
        self.assertEqual(['attachment:101', 'attachment:104', 'attachment:102'],
                         [i['object'] for i in images.queue(site)])
        everything = [i['object'] for i in images.queue(site, include_all=True)]
        self.assertEqual(['attachment:101', 'attachment:104', 'attachment:103', 'attachment:106', 'attachment:102'],
                         everything, 'unused and noindex-only images only with --all; complete 105 never')
        first = images.queue(site)[0]
        self.assertEqual((['alt', 'title', 'description'], 2, 1, 'en'),
                         (first['needs'], first['pages'], first['featured'], first['lang']))
        self.assertEqual({'post:1', 'post:3'}, {u['object'] for u in first['uses']})
        self.assertTrue(images.queue(site)[-1]['pages_have_alt'])
        self.assertEqual(['attachment:101', 'attachment:102'],
                         [i['object'] for i in images.queue(site, fields=('title',))])

    def test_fetch(self):
        site = self.site()
        png = b'\x89PNG\r\n\x1a\n' + b'0' * 40
        served = {'https://example.test/wp-content/uploads/2026/05/calc-chart-1024x576.png': png,
                  'https://example.test/wp-content/uploads/2026/05/team-photo.jpg': b'<html>not an image</html>'}

        class Response(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        class Opener:
            asked = []

            def open(self, request, timeout):
                self.asked.append(request.full_url)
                return Response(served[request.full_url])

        self.edit_csv('media/images.csv', lambda rows, cols: [r.update(preview_url='https://evil.test/x.png')
                                                              for r in rows if r['object'] == 'attachment:103'])
        site = changes.pick_site(self.path, 1)
        out = os.path.join(self.tmp, 'images')
        opener = Opener()
        items = [{'object': k} for k in ('attachment:101', 'attachment:102', 'attachment:103', 'attachment:104',
                                         'attachment:999')]
        results = {r['object']: r for r in images.fetch(site, items, out, pause=0, opener=opener)}
        self.assertEqual('ok', results['attachment:101']['status'])
        self.assertTrue(os.path.isfile(os.path.join(out, '101.png')))
        self.assertEqual('skipped:format', results['attachment:102']['status'], 'HTML is no image')
        self.assertEqual('skipped:host', results['attachment:103']['status'])
        self.assertEqual('skipped:format', results['attachment:104']['status'], 'SVG has no preview')
        self.assertEqual('skipped:unknown', results['attachment:999']['status'])
        self.assertNotIn('https://evil.test/x.png', opener.asked, 'another host is never asked')
        again = {r['object']: r for r in images.fetch(site, items[:1], out, pause=0, opener=opener)}
        self.assertEqual('already fetched', again['attachment:101']['detail'])
        small = {r['object']: r for r in images.fetch(site, items[:1], os.path.join(self.tmp, 'small'),
                                                       max_bytes=10, pause=0, opener=opener)}
        self.assertEqual('skipped:size', small['attachment:101']['status'])
        self.assertEqual({'jpg', 'gif', 'webp'}, {images.sniff(b'\xff\xd8\xff\xe0'), images.sniff(b'GIF89a..'),
                                                  images.sniff(b'RIFF\x00\x00\x00\x00WEBPVP8 ')})
        handler = images.SameSiteRedirects({'example.test'})
        with self.assertRaises(images.urllib.error.HTTPError) as raised:
            handler.redirect_request(None, None, 302, 'Found', {}, 'https://evil.test/x.png')
        if raised.exception.fp is not None:  # Python 3.9: an error without a body has nothing to close
            raised.exception.close()

    def test_to_changes_and_check(self):
        site = self.site()
        answers = [
            {'object': 'attachment:101', 'alt': 'Savings grow faster with compound interest than with simple',
             'title': 'Compound interest growth chart',
             'description': 'Line chart of a balance over ten years with compound and with simple interest.',
             'note': 'chart on the guide'},
            {'object': 'attachment:105', 'alt': 'Another alt'},
            {'object': 'attachment:104', 'decorative': True, 'alt': 'ignored', 'description': 'The Example logo.'},
            {'object': 'attachment:999', 'alt': 'x'},
            {'object': 'attachment:101', 'alt': 'twice'},
        ]
        rows, decorative, problems = images.to_changes(site, answers)
        self.assertEqual([('attachment:101', 'image_alt'), ('attachment:101', 'image_title'),
                          ('attachment:101', 'image_description'), ('attachment:104', 'image_description')],
                         [(r['object'], r['field']) for r in rows])
        self.assertEqual('calc-chart', rows[1]['old'], 'old is the stored title')
        self.assertEqual('chart on the guide', rows[0]['reason'])
        self.assertEqual(['attachment:104'], [d['object'] for d in decorative])
        self.assertEqual(3, len(problems), problems)
        overwrite, _d, _p = images.to_changes(site, answers[1:2], overwrite=True)
        self.assertEqual('Loan calculator form', overwrite[0]['old'])
        path = os.path.join(self.tmp, 'changes-images.csv')
        images.write_csv(path, spec.CHANGES_COLUMNS, rows)
        header, read = changes.read(path)
        found, bad = changes.check_rows(site, header, read)
        self.assertEqual(set(), bad, [p for p in found.items if p[0] == 'error'])

    def test_changes_rules_for_images(self):
        site = self.site()
        rows = [
            ['attachment:101', 'image_alt', '', 'Savings chart', 'ok'],
            ['attachment:101', 'image_title', 'wrong', 'Savings chart', 'old differs'],
            ['attachment:999', 'image_alt', '', 'X', 'unknown'],
            ['attachment:102', 'seo_title', '', 'X', 'SEO box field on an image'],
            ['post:1', 'image_alt', '', 'X', 'image field on a post'],
            ['attachment:102', 'image_alt', '', 'Team <b>photo</b>', 'markup'],
            ['attachment:105', 'image_description', 'The loan calculator with amount, rate and term fields.',
             'New text', 'overwrites'],
            ['attachment:104', 'image_alt', '', 'Image of the Example logo', 'filler'],
        ]
        path = os.path.join(self.tmp, 'changes.csv')
        with open(path, 'w', encoding='utf-8', newline='') as handle:
            writer = csv.writer(handle)
            writer.writerow(spec.CHANGES_COLUMNS)
            writer.writerows(rows)
        header, read = changes.read(path)
        found, bad = changes.check_rows(site, header, read)
        self.assertEqual({3, 4, 5, 6, 7}, bad)
        warnings = ' '.join(p[4] for p in found.items if p[0] == 'warning')
        self.assertIn('overwrites a text an editor wrote', warnings)
        self.assertIn('image of', warnings)

    def test_older_bundle_without_later_columns(self):
        """A column a later format added is no error in an older bundle (spec.COLUMN_SINCE)."""
        self.edit_csv('media/images.csv', lambda _rows, columns: columns.remove('lang'))
        self.assertIn(('missing_column', 'images.csv'), self.codes(self.path))
        spec.COLUMN_SINCE['media/images.csv'] = {'lang': '1.99'}
        try:
            self.assertNotIn(('missing_column', 'images.csv'), self.codes(self.path))
        finally:
            spec.COLUMN_SINCE.clear()

    def test_older_bundle_without_media(self):
        manifest = os.path.join(self.site1, 'manifest.json')
        with open(manifest, encoding='utf-8') as handle:
            data = json.load(handle)
        data['format'] = '1.0'
        data['parts'].pop('media')
        with open(manifest, 'w', encoding='utf-8') as handle:
            json.dump(data, handle)
        for rel in ('media/images.csv', 'media/uses.csv'):
            os.remove(os.path.join(self.site1, rel))
        codes = {p.code for p in B.check(self.path) if p.path.startswith('sites/1')}
        self.assertNotIn('unexplained_part', codes)
        rows, _sites = checks.run(self.path)
        self.assertFalse([r for r in rows if r['check'].startswith('image_')])


class DocsTest(unittest.TestCase):
    """bundle.md documents every file and column of spec.py."""

    def setUp(self):
        with open(os.path.join(ROOT, 'reference', 'bundle.md'), encoding='utf-8') as handle:
            self.text = handle.read()

    def section(self, rel):
        match = re.search(r'^#{2,4} `' + re.escape(rel) + r'`.*?$(.*?)(?=^#{2,4} |\Z)', self.text, re.M | re.S)
        self.assertIsNotNone(match, f'{rel} has no section in bundle.md')
        body = match.group(1)
        same = re.search(r'Same columns as `([^`]+)`', body)
        return body + (self.section(same.group(1)) if same else '')

    def test_csv_columns(self):
        for rel, columns in spec.CSV_FILES.items():
            body = self.section(rel)
            for column in columns:
                self.assertIn(f'`{column}`', body, f'{rel}: column {column} not documented')

    def test_json_and_jsonl_fields(self):
        for rel, fields in spec.JSON_FILES.items():
            body = self.section(rel)
            for field in fields:
                self.assertIn(f'`{field}`', body, f'{rel}: {field} not documented')
        for rel, definition in spec.JSONL_FILES.items():
            body = self.section(rel)
            for field in definition['fields']:
                self.assertIn(f'`{field}`', body, f'{rel}: {field} not documented')
            for section, keys in definition['sections'].items():
                for key in keys:
                    self.assertTrue(f'`{section}.{key}`' in self.text or f'`{key}`' in body,
                                    f'{rel}: {section}.{key} not documented')

    def test_parts_listed(self):
        for part in spec.PARTS:
            self.assertIn(f'`{part}`', self.text, f'part {part} not documented')


if __name__ == '__main__':
    unittest.main()
