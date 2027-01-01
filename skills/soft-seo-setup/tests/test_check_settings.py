"""Tests of scripts/check_settings.py against the generated catalog (reference/settings-schema.json).

    python3 -m unittest discover -s skills/soft-seo-setup/tests
"""

import contextlib
import copy
import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))

import check_settings as c  # noqa: E402

with open(os.path.join(HERE, '..', 'reference', 'settings-schema.json'), encoding='utf-8') as f:
    CATALOG = json.load(f)

SCHEMA = c.Schema(CATALOG)

GOOD = {
    'plugin': 'soft-seo',
    'format': 2,
    'site': 'https://example.com/',
    'exported': '2026-12-31T12:00:00Z',
    'groups': {
        'modules': {'redirections': True, '404_monitor': True, 'llms_txt': True},
        'titles': {
            'website_name': 'Example',
            'title_separator': '|',
            'pt_product_title': '%title% %sep% %sitename%',
            'pt_post_default_article_type': 'NewsArticle',
            'tax_post_tag_custom_robots': True,
            'tax_post_tag_robots': ['noindex', 'follow'],
        },
        'llms_txt': {'summary': 'Example sells things.', 'limit': 30},
    },
}


def run(data, schema=SCHEMA):
    report = c.check(data, schema)
    return report, [i for i in report.items if i['level'] == 'error'], [i for i in report.items if i['level'] == 'warning']


def with_change(path, value):
    data = copy.deepcopy(GOOD)
    node = data
    for key in path[:-1]:
        node = node.setdefault(key, {})
    node[path[-1]] = value
    return data


class CheckSettings(unittest.TestCase):

    def assert_error(self, data, where_part, schema=SCHEMA):
        _, errors, _ = run(data, schema)
        self.assertTrue(any(where_part in e['where'] for e in errors), [e['where'] + ': ' + e['message'] for e in errors])

    def assert_warning(self, data, where_part, schema=SCHEMA):
        _, _, warnings = run(data, schema)
        self.assertTrue(any(where_part in w['where'] for w in warnings), [w['where'] + ': ' + w['message'] for w in warnings])

    def test_good_file_passes(self):
        _, errors, warnings = run(GOOD)
        self.assertEqual([], errors)
        self.assertEqual([], warnings)

    def test_wrong_plugin_and_newer_format(self):
        self.assert_error(with_change(['plugin'], 'rank-math'), 'plugin')
        self.assert_error(with_change(['format'], 99), 'format')

    def test_missing_site_is_a_warning_and_a_bad_one_an_error(self):
        data = copy.deepcopy(GOOD)
        del data['site']
        self.assert_warning(data, 'site')
        self.assert_error(with_change(['site'], 'example.com'), 'site')

    def test_unknown_group_and_key(self):
        self.assert_error(with_change(['groups', 'nope'], {'a': 1}), 'groups.nope')
        self.assert_error(with_change(['groups', 'titles', 'not_a_setting'], 'x'), 'groups.titles.not_a_setting')

    def test_pattern_keys_of_any_post_type(self):
        _, errors, _ = run(with_change(['groups', 'titles', 'pt_recipe_show_date'], False))
        self.assertEqual([], errors)
        # The longest suffix wins: an archive title is not a single title.
        field, type_name = SCHEMA.field('titles', 'pt_product_archive_title')
        self.assertEqual(('pt_{post_type}_archive_title', 'product'), (field['id'], type_name))

    def test_choices_types_and_ranges(self):
        self.assert_error(with_change(['groups', 'titles', 'title_separator'], '~'), 'title_separator')
        self.assert_error(with_change(['groups', 'titles', 'noindex_search'], 'yes'), 'noindex_search')
        self.assert_error(with_change(['groups', 'llms_txt', 'limit'], 5000), 'llms_txt.limit')
        self.assert_error(with_change(['groups', 'titles', 'robots_global'], ['index', 'noindex']), 'robots_global')
        self.assert_error(with_change(['groups', 'titles', 'facebook_url'], 'facebook.com/example'), 'facebook_url')

    def test_module_dependency_and_build(self):
        # No module of the plugin needs another one today and all of them are in the build: a catalog that has both.
        catalog = copy.deepcopy(CATALOG)
        catalog['modules']['links']['depends_on'] = ['redirections']
        catalog['modules']['acf']['in_build'] = False
        schema = c.Schema(catalog)
        data = with_change(['groups', 'modules', 'links'], True)
        data['groups']['modules']['redirections'] = False
        self.assert_error(data, 'groups.modules.links', schema)
        # A module left out of the build only warns: the target site's build may have it.
        self.assert_warning(with_change(['groups', 'modules', 'acf'], True), 'groups.modules.acf', schema)
        self.assert_error(with_change(['groups', 'modules', 'nope_module'], True), 'groups.modules.nope_module')

    def test_group_of_a_module_that_may_be_off(self):
        self.assert_warning(with_change(['groups', 'robots_txt'], {'ai_crawlers': 'training'}), 'groups.robots_txt')
        data = with_change(['groups', 'robots_txt'], {'ai_crawlers': 'training'})
        data['groups']['modules']['robots_txt'] = True
        _, errors, warnings = run(data)
        self.assertEqual([], errors)
        self.assertFalse(any('robots_txt' in w['where'] for w in warnings))

    def test_secret_needs_the_flag(self):
        # No field of the plugin is a secret today: a catalog that has one.
        catalog = copy.deepcopy(CATALOG)
        catalog['groups']['general']['sections'][0]['fields'].append({'id': 'api_key', 'type': 'text', 'label': 'Key', 'default': '', 'secret': True})
        schema = c.Schema(catalog)
        data = with_change(['groups', 'general'], {'api_key': 'a-secret'})
        self.assert_error(data, 'api_key', schema)
        data['secrets'] = True
        _, errors, _ = run(data, schema)
        self.assertFalse(any('api_key' in e['where'] for e in errors))

    def test_object_ids_are_warned(self):
        self.assert_warning(with_change(['groups', 'titles', 'organization_logo'], 123), 'organization_logo')
        self.assert_warning(with_change(['groups', 'titles', 'about_page'], '45'), 'about_page')

    def test_setting_behind_a_switch(self):
        data = copy.deepcopy(GOOD)
        data['groups']['titles']['pt_post_robots'] = ['noindex', 'follow']
        self.assert_warning(data, 'pt_post_robots')
        data['groups']['titles']['pt_post_custom_robots'] = True
        _, _, warnings = run(data)
        self.assertFalse(any('pt_post_robots' in w['where'] for w in warnings))

    def test_unknown_variable(self):
        self.assert_warning(with_change(['groups', 'titles', 'pt_post_title'], '%title% %sep% %brandname%'), 'pt_post_title')
        _, _, warnings = run(with_change(['groups', 'titles', 'pt_post_title'], '%title% %customterm(genre)% %sep% %sitename%'))
        self.assertEqual([], warnings)

    def test_repeater_columns(self):
        data = with_change(['groups', 'modules', 'image_seo'], True)
        data['groups']['image_seo'] = {'replacements': [{'find': 'IMG_', 'replace': ''}]}
        _, errors, _ = run(data)
        self.assertEqual([], errors)
        data['groups']['image_seo']['replacements'][0]['colour'] = 'red'
        self.assert_error(data, 'replacements[0].colour')

    def test_the_example_of_the_skill_passes(self):
        with open(os.path.join(HERE, '..', 'SKILL.md'), encoding='utf-8') as f:
            text = f.read()
        example = json.loads(text.split('```json\n', 1)[1].split('```', 1)[0])
        _, errors, warnings = run(example)
        self.assertEqual([], errors)
        self.assertEqual([], warnings)

    def test_cli_exit_codes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            good = os.path.join(tmp, 'good.json')
            bad = os.path.join(tmp, 'bad.json')
            with open(good, 'w', encoding='utf-8') as f:
                json.dump(GOOD, f)
            with open(bad, 'w', encoding='utf-8') as f:
                json.dump(with_change(['groups', 'nope'], {}), f)
            schema = os.path.join(HERE, '..', 'reference', 'settings-schema.json')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(0, c.main([good, '--schema', schema, '--json']))
                self.assertEqual(1, c.main([bad, '--schema', schema, '--json']))
                self.assertEqual(2, c.main([os.path.join(tmp, 'missing.json')]))


if __name__ == '__main__':
    unittest.main()
