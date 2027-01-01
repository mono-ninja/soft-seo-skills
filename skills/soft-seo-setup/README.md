# soft-seo-setup

An agent skill that writes the settings file of the **Soft SEO** plugin for a site: from the site's address and topic
to the JSON that Soft SEO → Tools → Backup & transfer → Import (or `wp soft-seo settings import`) reads. It looks at the
public site, asks only what it could not find, picks titles, schema, indexing rules and modules with reasons, and checks
the file before handing it over with a list of manual steps.

Its sibling [`soft-seo-analyst`](../soft-seo-analyst/) works the other way round: it reads the export of a running site
and recommends changes.

**Ask for, for example**

- "Soft SEO settings for https://example.com/, a book catalogue with genres."
- "We move from Yoast to Soft SEO. Which settings should I add after the import?"
- "Check this Soft SEO settings file before I import it."

## Files

| File | What it is |
|---|---|
| `SKILL.md` | the workflow the agent follows |
| `reference/settings.md` | the catalog of every setting — **generated**, do not edit |
| `reference/settings-schema.json` | the same catalog as data, for the checker — **generated**, do not edit |
| `reference/recipes.md` | what to choose and why, by site type; questions worth asking; manual steps |
| `reference/import.md` | the file format and what the import does with it |
| `scripts/check_settings.py` | the offline check of a settings file (Python 3.9+, standard library) |
| `scripts/dump_schema.php` | writes `settings-schema.json` from the plugin (run with `wp eval-file`) |
| `scripts/schema_md.py` | writes `settings.md` from `settings-schema.json` |
| `tests/` | tests of the checker against the catalog |

Installation: [README of the repository](https://github.com/mono-ninja/soft-seo-skills#install). The checker also works by hand:

```bash
python3 scripts/check_settings.py soft-seo-settings-example.com.json
```

## Keeping it current

The catalog comes from the plugin. When a settings field, a default, a choice, a module or a variable changes,
regenerate both files on a site where Soft SEO is active — best a clean one with a custom post type that has an archive
and a custom taxonomy, because some fields exist only for them:

```bash
wp eval-file scripts/dump_schema.php > reference/settings-schema.json
python3 scripts/schema_md.py
python3 -m unittest discover -s tests
```

The dump reads every module, running or not; the address and the name of the reference site are replaced by
`example.com` / `Example`. `recipes.md` and `import.md` are written by hand: keep them in step with the plugin.
