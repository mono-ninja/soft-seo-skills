# Deliverables: what Soft SEO takes back

A recommendation the admin can apply in minutes beats a paragraph. Wherever a Soft SEO importer or editor
exists, deliver a file in its exact format, say where it goes, and say how to dry-run it. Never write to a
site yourself; the admin applies and checks.

Order of preference: a **setting** (one change, every page) → a **template** → **per-object values** (a
file) → **theme code** through Soft SEO hooks → content work.

## The import files — `import/`

When the analysis leads to per-object work — and whenever the user asks for files to import — put them in an
`import/` folder of the report (`report.md` → Files), each one checked by its script against the same bundle:

| File | What it changes | Check | Applied in |
|---|---|---|---|
| `redirects.csv` | Redirections rules | `python3 scripts/redirects.py check import/redirects.csv --bundle BUNDLE` | Redirections → Import & export, or `wp soft-seo redirections import-csv FILE` (`--dry-run` first) |
| `changes.csv` | SEO-box fields (titles, descriptions, robots, canonicals, primary terms, social texts, SEO-box redirects) | `python3 scripts/changes.py check import/changes.csv --bundle BUNDLE` | Tools → Export for analysis → Apply changes, or `wp soft-seo export apply FILE` |
| `changes-images.csv` | alt, title, description of media library images (same format, objects `attachment:ID`; made by `images.py to-changes`) | `python3 scripts/changes.py check import/changes-images.csv --bundle BUNDLE` | the same Apply changes / `wp soft-seo export apply FILE` |
| `links.csv` | internal links in the text of posts | `python3 scripts/links.py check import/links.csv --bundle BUNDLE` | Tools → Export for analysis → Apply links, or `wp soft-seo export apply-links FILE` |

Rules:

- **Only files with something to do.** No empty files, no file "for completeness".
- **No errors left.** Run every check and fix the rows until it ends with `0 error(s)`; read each warning and
  either fix the row or say in `import/README.md` why it stays (e.g. a 301 from a published page that the
  editors will unpublish). A row you cannot make valid goes out of the file and into the report as a task.
- **One plan, three files.** The files must agree: a page that gets a redirect gets no new title in
  `changes.csv` and no new links pointing at it in `links.csv`; links point at the final address of a page,
  never at an address `redirects.csv` moves. A page moved through its SEO box (`changes.csv` `redirect_to`)
  needs no rule in `redirects.csv` — use one way per page.
- **Order of applying:** `redirects.csv` → `changes.csv` → `changes-images.csv` → `links.csv`, each checked first (its
  dry run or its table of rows) and looked at on the site before the next: redirects decide which addresses are final;
  links are written last, into text that no longer changes address.
- **Fresh bundle.** `changes.csv` and `links.csv` carry the values and sentences of the export: apply them soon
  after it. A row whose post changed since then is a conflict and is not applied — re-export and re-check.
- `import/README.md`, in the language of the report: the table above with the row count of each file, the
  order, what each check printed (errors 0, the warnings left and why), and the undo of each step (the undo
  files of Apply changes / Apply links; for redirects, a CSV export of the rules taken before the import).

## Settings — `soft-seo-settings.json`

Soft SEO → Tools → **Backup & transfer** → Import (capability `soft_seo_general`; each group also needs its own settings
capability), or `wp soft-seo settings import <file> --dry-run` then without `--dry-run`. Format = the Tools export
and the bundle's `site/settings.json` (a file without `format` is format 1; the plugin's own exports are format 2
and add `secrets` and `references`):

```json
{
  "plugin": "soft-seo",
  "site": "https://example.com/",
  "exported": "2026-11-28T12:00:00Z",
  "groups": {
    "titles": { "website_name": "Example", "title_separator": "-" },
    "modules": { "redirections": true, "404_monitor": true }
  }
}
```

- The upload is **checked first** ("Check the import": the modules it switches, each group with its status,
  warnings); the admin ticks the groups there and applies. Only keys that are fields of the group are applied,
  each through its field's sanitizer; **keys left out keep their current value** (merge), so a file may hold
  just the keys to change.
- `modules` switches modules in **dependency order** (any order in the file is fine); what cannot be switched is
  named with its reason (not in this build, unknown, unavailable, a dependency stays off). Switching a module on
  creates its tables. A `format` above 2 is refused.
- The group of a module the same file switches on is imported right after it (a second request the plugin makes
  by itself); the group of a module that stays off is left out, with why.
- **Keep `"site"` = the bundle's `site.home`.** A file whose `site` differs counts as another site's: fields that
  store IDs (About / Contact page, HTML sitemap page, sitemap exclusions, images such as the logo) are left alone
  unless the file carries `references` (the plugin's own export does), and the `site` address in texts and URLs
  is replaced by the target's (the admin can untick it; `--keep-urls`). Same site (or no `site`): IDs are used as
  written.
- A backup of all settings is taken before every import (Tools → Backup & transfer → backups: restore, download).
- Polylang: per-language texts (Homepage title / description) are translated in Languages → Translations
  (context `soft-seo`), not in the settings file.
- For a multisite network: one file for the shared keys, imported on every site (or set on one site and copied with
  Network Admin → Soft SEO → Copy settings); then the per-language keys by hand.
- Never put a password, a key or a token into a file you hand around.

## Per-object SEO values — `changes.csv`

For the SEO box fields of many posts / terms / authors, and the texts of images. Columns:

| Column | Meaning |
|---|---|
| `object` | `post:ID`, `term:ID`, `user:ID` from the bundle; `attachment:ID` of `media/images.csv` for the image fields |
| `field` | one of: `seo_title`, `seo_description`, `focus_keyword`, `robots`, `advanced_robots`, `canonical_url`, `primary_term`, `is_pillar_content`, `social_facebook_title`, `social_facebook_description`, `social_twitter_title`, `social_twitter_description`, `redirect_to`, `redirect_type` (users: titles and descriptions only) |
| `old` | the stored value from the bundle, in the notation below (`''` = nothing stored, the object inherits) |
| `new` | the value to store, or `DELETE` to clear it (back to the template) |
| `reason` | one line: why |

Notation: `robots` = `noindex,follow`; `advanced_robots` = `max-snippet=-1,max-image-preview=large`;
`focus_keyword` = `main keyword,second`; `is_pillar_content` = `yes` / `no`; `primary_term` = the slug of a
term of the post type's primary taxonomy (an **unknown slug clears** the primary term); a redirect needs both
`redirect_type` and `redirect_to` (410 / 451 need no target).

Titles and descriptions may use variables; end own titles with ` %sep% %sitename%` to keep the brand. Write
them in the object's language; keep titles ≤ 60 and descriptions ≤ 160 characters after variables.

**Images** (`attachment:ID`, from a bundle with the part "Images"): `image_alt`, `image_title`,
`image_description` — plain text, no variables. Alt and title are one line without HTML (the plugin refuses
anything else); alt ≤ 100 characters, title ≤ 60, description ≤ 300. Whoever applies them must be allowed to edit
the image. Write them with the method of `analyses.md` → A11 (look at every image; `images.py to-changes` builds the
rows with `old` from the bundle) and keep them in their own file, `import/changes-images.csv`, so the editors review
them apart. An `<img>` that was inserted with an empty alt shows the new library alt only while Image SEO runs with
"Use the media library alt text" (`plugin.md` → Stored data).

Always:

```bash
python3 scripts/changes.py check changes.csv --bundle BUNDLE [--site BLOG_ID]
```

It refuses unknown objects and fields, an `old` that is not the stored value, contradicting robots, unknown
primary terms, redirects without a type; warns about lengths and no-ops.

How it reaches the site: Soft SEO → Tools → Export for analysis → **Apply changes** (upload, a table of every row with
now → new and `ok` / `same` / `conflict` / `error`, apply the chosen rows, download the undo file), or
`wp soft-seo export apply changes.csv --dry-run`, then without `--dry-run` (writes `changes.csv.undo.csv`). Needs the
module Export for analysis switched on (`environment.modules.data_export.running`). A row whose stored value is no
longer `old` is a conflict and stays as it is on the site. Without the module: give the editors a table (object, URL,
field, new value) and say so in the report.

## Internal links — `links.csv`

For links in the **text** of posts (orphans, underlinked pages, dead ends: `analyses.md` A8). Needs a bundle
exported with `--content` (`content.text`). Columns:

| Column | Meaning |
|---|---|
| `object` | `post:ID` — the post whose text gets (or loses) the link; posts and pages only |
| `action` | `add` (empty = add) or `remove` (unwraps the link to `target` whose whole text is the anchor) |
| `anchor` | the exact words to link, 2–100 characters, **copied from the post's own text** |
| `target` | `post:ID`, `term:ID` or an absolute URL of this site; the plugin builds the URL itself |
| `context` | the sentence around the anchor, copied from `content.text`; must contain the anchor and occur once in the post |
| `reason` | one line: why this link helps |

Rules:

- Never write new text: an anchor that is not already in the post cannot be linked. Pick words that describe
  the target (not "click here"), at most one link per target per post, at most 10 new links per post per file,
  only targets of the post's language, never the post itself, preferably indexable targets.
- The context is the conflict check, like `old` in `changes.csv`: when the post's text no longer contains it, the
  row is not applied. Copy it whole from `content.text` (whitespace may differ, words may not).
- Whole words only: the plugin links the first occurrence of the anchor inside the context that starts and ends at
  a word boundary ("rate" never inside "accurate"); `links.py` warns when the context has none.
- The plugin also refuses what the bundle does not show: anchors in headings, inside existing links, buttons, code,
  raw HTML, Gutenberg blocks other than paragraphs and lists, inside shortcodes not known to print their content as
  HTML (a theme's own shortcodes — the site names them in the `soft_seo/export/link_shortcodes` filter), or across
  formatting (`<strong>`), and posts someone has open in the editor. Expect a few refusals and list them for the
  editors.
- `content.text` is cut at 20,000 characters: a context beyond that cannot be checked here (`links.py` warns).

Always:

```bash
python3 scripts/links.py check links.csv --bundle BUNDLE [--site BLOG_ID]
```

How it reaches the site: Soft SEO → Tools → Export for analysis → **Apply links** (upload, a table of every row
with `ok` / `same` / `conflict` / `error`, apply the chosen rows, download the undo file — `remove` rows that take
the links out again), or `wp soft-seo export apply-links links.csv --dry-run`, then with `--user=<admin>` and
without `--dry-run` (writes `links.csv.undo.csv`). Each changed post is saved once, with a revision; its modified
date stays. Needs a user with unfiltered HTML (on multisite a super admin).

## Redirects — `redirects.csv`

Soft SEO → Redirections → **Import & export** → Import CSV, or `wp soft-seo redirections import-csv FILE --dry-run`,
then without `--dry-run`. The admin import has **no** dry run: export the rules as CSV first, or use WP-CLI. Needs the
module Redirections. Columns:

`id, source, matching, destination, type, category, status, ignore`

- `matching`: `exact` (normal), `contains`, `start`, `end`, `regex`; `type`: `301` (default), `302`, `307`,
  `410`, `451` (no destination); `status`: `active` / `inactive`; `ignore`: `case` or empty; `category`: slugs,
  created when missing.
- Rows sharing an `id` are one rule with several sources; leave `id` empty for new rules.
- An `id` never updates an existing rule: a source that already exists is **skipped** (a second import changes
  nothing). To change a rule's target, put a row with `destination = DELETE` for that exact source first, then
  the new rule (only exact sources can be deleted this way). Target, type and status of a multi-source rule
  come from the first row of its `id`.
- Exact sources are site-relative paths (`/old-page/`); destinations relative or absolute.
- Write commas; the import (and `redirects.py`) also reads a file a spreadsheet saved with semicolons or tabs.
- Before delivering: no chains (point every rule at the final URL), no loops, no target that is a 404 or
  noindex. Big moves (URL structure): small batches, each checked.

Always:

```bash
python3 scripts/redirects.py check redirects.csv --bundle BUNDLE [--site BLOG_ID]
```

It refuses what the import would silently change or skip (an unknown matching / type / status, a source on
another host or the home page, a missing destination, the same source twice, a rule to itself) and, from the
bundle, chains and loops through this file, the site's rules, SEO-box redirects and checked links; it warns about
sources that already have a rule (skipped unless a `DELETE` row comes first), published pages behind an exact
source, pattern sources that catch published pages, destinations that are noindex, unpublished, canonicalized
elsewhere or not found, and prints how many logged 404s the file answers. It cannot see redirects of the theme
or other plugins: say so.

## URL aliases — JSON

Soft SEO → URL Aliases → **Import & export** (Mapping Multiple URLs format plus Soft SEO keys):
`regular_expression`, `category` (`page|post|custom-post-types|category|tag|taxonomy`), `page_or_post_id` or
`page_or_post_slug`, `post_of_custom_post_type` (for `custom-post-types`; an empty slug = the type's archive),
`object_type` / `object_subtype` with `page_or_post_id` (the only way to terms of any taxonomy),
`primary_url` 0/1, `own_page` 0/1 (ignored when `primary_url` = 1), `status`, `note`. A regex that already
exists is kept as it is, even with another target. Dry run available. Use only when one object must answer at
several URLs.

## robots.txt and llms.txt

Soft SEO → Settings → Indexing → Robots.txt / llms.txt (modules `robots_txt`, `llms_txt`). Deliver the full text:

- robots.txt: the editor starts from what the site serves; it checks the rules live and tests URLs. Keep
  `Sitemap: {home}sitemap_index.xml`. Do not block CSS / JS / uploads.
- llms.txt: mode "Write it yourself" takes Markdown served as written; the automatic mode builds it from
  content. One file per (multisite) site: every Polylang language domain of that site serves the same file.

## Schema

- Per page: SEO box → Schema → **Write your own JSON-LD** (one node, a list or an `@graph`; `@context`
  optional; `%variables%` allowed in values; a node without `@type` is dropped).
- Many pages: **Schema Templates** (Soft SEO menu): one node + conditions — include (post type, taxonomy,
  term, front page …), exclude, or **insert** (merge fields into a node of a given `@type`).
- Per post type: Titles & Meta → `{Type}` → Default schema type for {Type} and Article type for {Type}. A template of
  a main type included by post type, post or front page takes the default's place; next to a template for the whole
  site set the default to none, or the page prints two.
- Publisher: Titles & Meta → Knowledge graph.
- Deliver ready JSON-LD files and say where each is pasted; give a resolved example of what a page then prints
  for validator.schema.org.

## Theme or plugin code

When the data lives outside the SEO box (custom fields of a theme, a calculator's own data), deliver PHP that uses
Soft SEO's hooks — never edits of Soft SEO itself. The plugin has no field for custom PHP on purpose, so say where each
piece goes, by what it depends on:

| The code depends on … | Where it goes | Example |
|---|---|---|
| the theme's functions, meta or templates | the theme (a child theme when the theme is updated from outside), in a file of its own required from `functions.php`, guarded by `class_exists( '\Softoria\SoftSEO\SoftSEO' )` | a calculator's WebApplication and FAQ nodes, an ItemList in the order the theme shows |
| the site or the network, not the theme | a must-use plugin (`wp-content/mu-plugins/`) or the site's own plugin | a robots rule for one section of the site |
| nothing stable: an urgent fix, an experiment | a code snippets plugin — temporary; name the file it should move to and guard every theme function with `function_exists()` | drop a node from the graph until the next theme release |

Put the file in the report's file table with its target path, and say what checks it (validator.schema.org, `curl` of
the page). Soft SEO's own filters run late (`soft_seo/json_ld` and the head filters at `wp_head`), so a hook added from
a snippet or a must-use plugin is in time.

The hooks:

| Need | Hook |
|---|---|
| title / description from other data | `soft_seo/title`, `soft_seo/description` (or a variable via `soft_seo_register_variable()` used in the template) |
| robots / canonical rules | `soft_seo/robots`, `soft_seo/canonical` |
| add / change JSON-LD nodes | `soft_seo/json_ld` (the whole graph; the only way to context nodes), `soft_seo/schema/entity` (SEO-box and template entities), `soft_seo/schema/article` (the default Article), `soft_seo/schema/person` (the author) |
| breadcrumbs | `soft_seo/breadcrumbs/trail` |
| social image | `soft_seo/social/image` |
| drop posts from the XML sitemap | `soft_seo/sitemap/posts_sql` (keep ` GROUP BY p.ID` and the trailing `ORDER BY`; add no `LIMIT`) — `soft_seo/indexable/post` does not reach the sitemap lists |

A theme built for Yoast (`wpseo_*`) or Rank Math (`rank_math/*`) filters needs these equivalents.
