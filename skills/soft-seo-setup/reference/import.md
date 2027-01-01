# The settings file and what the import does with it

Soft SEO reads the file in Soft SEO → Tools → Backup & transfer → "Check the file" (then Apply), or with
`wp soft-seo settings import <file> [--dry-run] [--keep-urls] [--groups=a,b] [--yes]`. This page is what a file author
needs to know of the format (version 2).

## Shape

```json
{
  "plugin": "soft-seo",
  "format": 2,
  "site": "https://example.com/",
  "exported": "2026-12-31T12:00:00Z",
  "secrets": false,
  "groups": {
    "modules": { "redirections": true, "404_monitor": true, "llms_txt": true },
    "titles": { "title_separator": "|", "website_name": "Example", "pt_post_default_article_type": "BlogPosting" },
    "llms_txt": { "summary": "Example sells …", "post_types": [ "post", "page" ] }
  }
}
```

| Key | Meaning |
|---|---|
| `plugin` | always `soft-seo`, or the file is refused |
| `format` | `2`. A file without it is format 1 (older exports); a higher number is refused |
| `version` | the Soft SEO version that wrote it (the plugin's own exports) — information only, never checked |
| `site` | the home URL of the site the values are for. **Write the target site's home URL** (below why) |
| `exported` | ISO 8601 time — information only |
| `secrets` | whether the file holds secret fields; `false` for anything a person writes |
| `groups` | settings group → `{ field key: value }`; `modules` → `{ module id: true / false }` |
| `references` | only in the plugin's own exports (portable descriptions of object IDs); a written file has none |

## What happens on Apply

1. A backup of all current settings is saved (Tools → Backup & transfer → Backups; restore or download it later).
2. **Modules first**, whatever their order in the file: switches off before switches on, a module after
   the modules it needs. What cannot be switched is reported with its reason: unknown to this version, or
   unavailable on this site (a required plugin is missing).
3. **Groups.** Only the groups ticked on the check screen (CLI: `--groups`, default all). A group of a
   module counts only while that module runs; the groups of modules the file just switched on are imported
   right after, in a second request the plugin makes by itself (CLI: a second process). A group of a module
   that stays off is left out, with why.
4. Inside a group, **only keys that are fields** of it are taken — anything else is dropped (the check
   screen counts them as "unknown to this version"). Each value goes through its field's own sanitizer, like
   a save on the Settings screen: a value outside a field's choices becomes the field's default.
5. **Merge:** keys left out keep their current value. A file can hold just the keys to change.
6. Each group needs its own capability (`titles` → `soft_seo_titles`, …); an administrator has them all.
   WP-CLI without `--user` is not checked.

## Why `site` must be the target's home URL

The import compares `site` with the target's `home_url()` (scheme and trailing slash aside):

- **The same site** (or no `site`): object IDs are taken as written, nothing is replaced.
- **Another site** (a staging copy, a different domain): fields that store object IDs — images (logo,
  default sharing image), About / Contact pages, the HTML sitemap page, sitemap exclusions — are found again
  only through `references`, which a written file does not have, so they are **left unchanged**; and the
  source address is replaced by the target's in every text and URL (the admin can untick it).

So a file written for `https://example.com/` must say `"site": "https://example.com/"`. If the user wants
one file for staging and production, write it for production and tell them that on staging the address
replacement will turn production URLs into staging ones (that is what it is for).

## Object IDs

Image fields (`organization_logo`, `open_graph_image`, `homepage_facebook_image` …), `about_page` /
`contact_page`, `html_sitemap_page`, `exclude_posts` / `exclude_terms` / `exclude_users` store IDs of the target site. You cannot know them from outside. Leave them out and list them as manual steps
("Titles & Meta → Knowledge graph → Logo: choose the square logo"), unless the user gives IDs they checked
on that very site.

## Secrets

The settings hold no passwords or API keys today. Never put one into the file; if a later version marks a field
*secret* in `settings.md`, tell the user where to paste it instead.

## Per post type and taxonomy keys

`pt_{post_type}_…` and `tax_{taxonomy}_…` exist once per post type / taxonomy **of that site**. A key for a
type the site does not have is dropped. Use the slugs you found (see the research step), and only the
common ones (`post`, `page`, `category`, `post_tag`) when you could not find out.

## Multilingual and multisite

- Polylang: titles and descriptions per language are translated in Languages → Translations (group
  `soft-seo`), not in this file — the file holds the default language's text.
- Multisite: one file per site (each with its own `site`). Shared keys can be the same file content with a
  different `site` each.

## Checking a file

1. `python3 scripts/check_settings.py <file>` — offline, against the plugin's settings catalog.
2. The plugin's own check before applying: Tools → Backup & transfer → "Check the file" (it lists the modules it
   will switch, every group with its status and the number of settings that change), or
   `wp soft-seo settings import <file> --dry-run`.
