#!/usr/bin/env python3
"""Checks a Soft SEO settings file (Tools → Backup & transfer import, format 2) before it goes to a site.

    python3 scripts/check_settings.py soft-seo-settings.json [--schema reference/settings-schema.json] [--json]

Errors are what the plugin would refuse or silently drop (an unknown key, a value outside a field's
choices, a module whose dependency stays off, a secret in a file that says it has none). Warnings are
what imports but may not do what was meant (an object ID, a setting hidden behind a switch left off,
an unknown variable, a module group whose module may be off). The plugin's own check — Tools →
Backup & transfer → "Check the file", or `wp soft-seo settings import <file> --dry-run` — is the last
word: it knows the site's real post types, pages and modules.

Exit status: 0 = no errors, 1 = errors, 2 = the file or the schema cannot be read. Standard library only.
"""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SCHEMA = os.path.join(HERE, '..', 'reference', 'settings-schema.json')

ROBOTS_PAIRS = (('index', 'noindex'), ('follow', 'nofollow'))
ADVANCED_KEYS = {'max-snippet', 'max-video-preview', 'max-image-preview'}
IMAGE_PREVIEW = {'none', 'standard', 'large'}
REF_KEYS = {'attachment': ('file',), 'post': ('type', 'path'), 'term': ('taxonomy', 'slug'), 'user': ('slug',)}
VARIABLE = re.compile(r'%([A-Za-z0-9_-]+)(?:\([^%()]*\))?%')
TEXT_TYPES = {'text', 'textarea', 'code', 'variable_text', 'url', 'hidden'}


class Report:
    def __init__(self):
        self.items = []

    def add(self, level, where, message):
        self.items.append({'level': level, 'where': where, 'message': message})

    def error(self, where, message):
        self.add('error', where, message)

    def warning(self, where, message):
        self.add('warning', where, message)

    def info(self, where, message):
        self.add('info', where, message)

    def count(self, level):
        return sum(1 for i in self.items if i['level'] == level)


class Schema:
    def __init__(self, data):
        self.data = data
        self.format = int(data.get('format', 2))
        self.modules = data.get('modules', {})
        self.groups = {}
        for group, g in data.get('groups', {}).items():
            exact, patterns = {}, []
            for section in g.get('sections', []):
                for field in section.get('fields', []):
                    m = re.match(r'^(pt|tax)_\{(post_type|taxonomy)\}_(.+)$', field['id'])
                    if m:
                        patterns.append((m.group(1) + '_', '_' + m.group(3), field))
                    else:
                        exact[field['id']] = field
            # The longest suffix first: pt_x_archive_title is "archive_title", not "title".
            patterns.sort(key=lambda p: -len(p[1]))
            self.groups[group] = {'meta': g, 'exact': exact, 'patterns': patterns}
        self.variables = {v['name'].strip('%').lower() for v in data.get('variables', [])}

    def field(self, group, key):
        """(field definition, the post type / taxonomy of a pattern key or '') or (None, '')."""
        g = self.groups[group]
        if key in g['exact']:
            return g['exact'][key], ''
        for prefix, suffix, field in g['patterns']:
            if key.startswith(prefix) and key.endswith(suffix) and len(key) > len(prefix) + len(suffix):
                return field, key[len(prefix):-len(suffix)]
        return None, ''


def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_value(report, where, field, value, secrets_flag):
    ftype = field.get('type', 'text')
    options = field.get('options')
    static = isinstance(options, dict)

    if field.get('secret') and value not in ('', None):
        if secrets_flag:
            report.warning(where, 'a secret (API key): keep this file private')
        else:
            report.error(where, 'a secret in a file whose "secrets" is not true: leave it out (the stored key stays) or set "secrets": true')

    if ftype == 'toggle':
        if not isinstance(value, bool):
            report.error(where, 'a switch takes true or false, not %s' % json.dumps(value))
        return
    if ftype in ('checkboxes', 'multiselect'):
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            report.error(where, 'a list of strings expected')
            return
        if static:
            bad = [v for v in value if v not in options]
            if bad:
                report.error(where, 'not among the choices: %s (choices: %s)' % (', '.join(bad), ', '.join(options)))
        if set(value) & {'index', 'noindex', 'follow', 'nofollow'}:
            for a, b in ROBOTS_PAIRS:
                if a in value and b in value:
                    report.error(where, 'contradicting robots directives: %s and %s' % (a, b))
        return
    if ftype in ('select', 'radio'):
        if is_number(value):
            value = str(value)
        if not isinstance(value, str):
            report.error(where, 'one value (a string) expected')
            return
        if static and value not in options:
            report.error(where, '"%s" is not among the choices: %s' % (value, ', '.join(options)))
        if field.get('refers') and value not in ('', '0'):
            report.warning(where, 'an object ID of the target site (%s): set it only with an ID you checked there, else leave it out and list it as a manual step' % field['refers'])
        return
    if ftype == 'number':
        if not is_number(value):
            report.error(where, 'a number expected')
            return
        if 'min' in field and value < field['min']:
            report.error(where, 'below the minimum %s' % field['min'])
        if 'max' in field and value > field['max']:
            report.error(where, 'above the maximum %s' % field['max'])
        return
    if ftype == 'image':
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            report.error(where, 'an attachment ID (a whole number) expected')
        elif value:
            report.warning(where, 'an attachment ID of the target site: set it only with an ID you checked there, else leave it out and list it as a manual step')
        return
    if ftype == 'advanced_robots':
        if value in ([], {}):
            return
        if not isinstance(value, dict):
            report.error(where, 'an object such as {"max-snippet": "-1", "max-image-preview": "large"} expected')
            return
        bad = set(value) - ADVANCED_KEYS
        if bad:
            report.error(where, 'unknown directives: %s' % ', '.join(sorted(bad)))
        if 'max-image-preview' in value and str(value['max-image-preview']) not in IMAGE_PREVIEW:
            report.error(where, 'max-image-preview is none, standard or large')
        return
    if ftype == 'repeater':
        if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
            report.error(where, 'a list of rows (objects) expected')
            return
        subs = {f['id']: f for f in field.get('fields', [])}
        for i, row in enumerate(value):
            for key, sub_value in row.items():
                if key not in subs:
                    report.error('%s[%d].%s' % (where, i, key), 'not a column of this list (columns: %s)' % ', '.join(subs))
                else:
                    check_value(report, '%s[%d].%s' % (where, i, key), subs[key], sub_value, secrets_flag)
        return
    # Text-like.
    if not isinstance(value, str):
        report.error(where, 'a string expected, not %s' % json.dumps(value)[:40])
        return
    if ftype == 'url' and value and not re.match(r'^https?://', value):
        report.error(where, 'an absolute http(s) URL expected')
    if field.get('refers') and value.strip():
        report.warning(where, 'object IDs of the target site (%s): set them only with IDs you checked there' % field['refers'])


def check_variables(report, where, value, known):
    if not isinstance(value, str):
        return
    for name in VARIABLE.findall(value):
        if name.lower() not in known:
            report.warning(where, 'unknown variable %%%s%%: it prints nothing' % name)


def default_of(field, type_name=''):
    """A field's default; for a per-type key, the default of that type when it differs by type."""
    seen = field.get('defaults_seen') or {}
    return seen.get(type_name, field.get('default'))


def show_if_value(field_values, schema, group, cond_field, type_name):
    key = cond_field.replace('{post_type}', type_name).replace('{taxonomy}', type_name)
    if key in field_values:
        return field_values[key], True
    field, field_type = schema.field(group, key)
    return (default_of(field, field_type) if field else None), False


def check(data, schema):
    report = Report()

    if not isinstance(data, dict):
        report.error('file', 'a JSON object expected')
        return report
    if data.get('plugin') != 'soft-seo':
        report.error('plugin', 'must be "soft-seo"')
    fmt = data.get('format')
    if fmt is None:
        report.warning('format', 'missing: the plugin reads it as format 1; write "format": %d' % schema.format)
    elif not isinstance(fmt, int) or fmt > schema.format:
        report.error('format', 'the plugin reads format %d or older' % schema.format)
    site = data.get('site')
    if not site:
        report.warning('site', 'missing: the import then treats the file as the target site\'s own; set the target\'s home URL')
    elif not isinstance(site, str) or not re.match(r'^https?://[^/\s]+', site):
        report.error('site', 'the home URL of the target site, e.g. https://example.com/')
    secrets_flag = data.get('secrets') is True
    if 'secrets' in data and not isinstance(data['secrets'], bool):
        report.error('secrets', 'true or false')
    for key in data:
        if key not in ('plugin', 'format', 'version', 'site', 'exported', 'secrets', 'groups', 'references'):
            report.warning(key, 'not a key of the settings file: ignored')

    groups = data.get('groups')
    if not isinstance(groups, dict) or not groups:
        report.error('groups', 'an object of settings groups expected')
        return report

    # Modules: what will run after the import (the file's switch, else the module's default).
    switches = groups.get('modules', {})
    if 'modules' in groups and not isinstance(switches, dict):
        report.error('groups.modules', 'an object of module id: true / false expected')
        switches = {}
    state = {mid: bool(m.get('default_enabled')) or bool(m.get('internal')) for mid, m in schema.modules.items()}
    for mid, on in switches.items():
        where = 'groups.modules.%s' % mid
        module = schema.modules.get(mid)
        if not isinstance(on, bool):
            report.error(where, 'true or false')
            continue
        if module is None:
            report.error(where, 'unknown module')
            continue
        if module.get('internal'):
            report.warning(where, 'an internal module: always on, the switch is ignored')
            continue
        if not module.get('in_build', True):
            report.warning(where, 'not in the plugin build of the catalog: skipped on import unless the target site has it')
        if on and module.get('requires'):
            report.info(where, 'runs only where: %s' % module['requires'])
        state[mid] = on
    for mid, on in switches.items():
        module = schema.modules.get(mid)
        if module and on is True and not module.get('internal'):
            for dep in module.get('depends_on', []):
                if not state.get(dep):
                    report.error('groups.modules.%s' % mid, 'needs %s, which stays off: add "%s": true' % (dep, dep))

    references = data.get('references', {})
    if references and not isinstance(references, dict):
        report.error('references', 'an object: group → field → reference')
        references = {}
    for group, fields in (references or {}).items():
        if not isinstance(fields, dict):
            report.error('references.%s' % group, 'an object: field → reference')
            continue
        for key, refs in fields.items():
            for ref in (refs if isinstance(refs, list) else [refs]):
                kind = ref.get('kind') if isinstance(ref, dict) else None
                if kind not in REF_KEYS or not all(ref.get(k) for k in REF_KEYS[kind]):
                    report.error('references.%s.%s' % (group, key), 'a reference is {kind: attachment|post|term|user, …} with %s' % '; '.join('%s: %s' % (k, ', '.join(v)) for k, v in REF_KEYS.items()))

    defaults_equal = 0
    for group, values in groups.items():
        if group == 'modules':
            continue
        where_group = 'groups.%s' % group
        if group not in schema.groups:
            report.error(where_group, 'unknown settings group')
            continue
        meta = schema.groups[group]['meta']
        module_id = meta.get('module')
        if module_id:
            module = schema.modules.get(module_id, {})
            if not module.get('in_build', True):
                report.warning(where_group, 'its module is not in the plugin build of the catalog: left out on import unless the target site has it')
            elif switches.get(module_id) is False:
                report.warning(where_group, 'its module is switched off by this file: the group is left out')
            elif module_id not in switches and not module.get('default_enabled'):
                report.warning(where_group, 'its module is off by default: add "modules": {"%s": true} or make sure it is on, else the group is left out' % module_id)
        if not isinstance(values, dict):
            report.error(where_group, 'an object of setting: value expected')
            continue
        for key, value in values.items():
            where = '%s.%s' % (where_group, key)
            field, type_name = schema.field(group, key)
            if field is None:
                report.error(where, 'not a setting of this group: the import drops it')
                continue
            check_value(report, where, field, value, secrets_flag)
            if field.get('type') in TEXT_TYPES:
                check_variables(report, where, value, schema.variables)
            if value == default_of(field, type_name) and default_of(field, type_name) is not None:
                defaults_equal += 1
            cond = field.get('show_if')
            # A default behind a switch is what every full export carries: only a change is worth a word.
            if cond and 'field' in cond and 'is' not in cond and value != default_of(field, type_name):
                current, in_file = show_if_value(values, schema, group, cond['field'], type_name)
                if 'not' in cond:
                    visible = current != cond['not']
                else:
                    want = cond.get('values', cond.get('value'))
                    visible = current in want if isinstance(want, list) else current == want
                if not visible:
                    shown = cond['field'].replace('{post_type}', type_name).replace('{taxonomy}', type_name)
                    report.warning(where, 'has no effect while %s is %s%s' % (shown, json.dumps(current), '' if in_file else ' (its default)'))
    if defaults_equal:
        report.info('groups', '%d values equal their default: harmless; leaving them out keeps the file short' % defaults_equal)
    return report


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    schema_path = DEFAULT_SCHEMA
    if '--schema' in argv:
        i = argv.index('--schema')
        schema_path = argv[i + 1]
        args = [a for a in args if a != schema_path]
    if not args:
        print(__doc__.strip())
        return 2
    try:
        with open(args[0], encoding='utf-8') as f:
            data = json.load(f)
        with open(schema_path, encoding='utf-8') as f:
            schema = Schema(json.load(f))
    except (OSError, ValueError) as e:
        print('cannot read: %s' % e)
        return 2

    report = check(data, schema)
    if '--json' in argv:
        print(json.dumps({'errors': report.count('error'), 'warnings': report.count('warning'), 'items': report.items}, ensure_ascii=False, indent=1))
    else:
        for item in report.items:
            print('%-7s %s: %s' % (item['level'], item['where'], item['message']))
        print('%d error(s), %d warning(s)' % (report.count('error'), report.count('warning')))
    return 1 if report.count('error') else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
