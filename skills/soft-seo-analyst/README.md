# soft-seo-analyst

An agent skill that analyzes a WordPress site running the **Soft SEO** plugin. It reads the ZIP of the module *Export
for analysis*, checks it with scripts and writes a report plus files Soft SEO imports back.

**Ask for, for example**

- "Analyze this Soft SEO export and write a report with an action plan."
- "Which titles and descriptions are missing, too long or repeated? Make a changes.csv."
- "Find thin categories and tags and tell me which to noindex, merge or write an intro for."
- "Which pages does nothing link to? Suggest internal links as links.csv."
- "Write alt texts for the images without one."
- "Compare the settings of these language sites."

**What is inside**

- `SKILL.md` — the instructions the agent follows.
- `reference/` — how the plugin decides what a page prints, the export format, the meaning of the numbers, the
  catalogue of analyses, the formats of the import files, the layout of the report.
- `scripts/` — Python 3.9+, standard library only: `bundle.py` (check / summary of an export), `checks.py` (the
  mechanical checks), `compare_sites.py` (settings of several sites side by side); `changes.py`, `links.py`,
  `redirects.py` (check a file before it is imported); `images.py` (image texts: queue, previews, batches, rows);
  `spec.py` (the export format in machine-readable form).
- `tests/` — a synthetic two-site export with planted problems (`fixture.py`) and the tests.

**Getting an export:** Soft SEO → Dashboard → switch on *Export for analysis*, then Soft SEO → Tools → *Export for
analysis* → Export → Download ZIP. With WP-CLI: `wp soft-seo export run --zip` (`--content` adds the text of every
post, `--network` exports every site of a multisite).

Installation: [README of the repository](https://github.com/mono-ninja/soft-seo-skills#install).

## Tests

From this folder:

```bash
python3 -m unittest discover -s tests -v
```

`scripts/spec.py`, `reference/bundle.md` and `tests/fixture.py` describe the same format as the plugin's export module:
change them together.
