# How Soft SEO decides what a page prints

Soft SEO is an SEO plugin for WordPress (PHP 8.3+, WordPress 7.1+) made of modules that are switched on and off,
with no external service. Read this before you explain a number or propose a fix: most SEO problems on a Soft SEO
site are a **setting**, a **template**, **per-object meta** or a **theme filter**, and the fix is in a different place
for each.

Names below are as in the admin (English interface). Settings live in **Soft SEO → Settings**, a side menu of
categories: **Basics** (General; Titles & Meta), **Indexing** (Sitemap, Robots.txt, llms.txt), **Links &
redirects**, **Content & media** (Schema, Image SEO). **Schema Templates** is its own item in the Soft SEO menu. A
module with its own screen (Redirections, URL Aliases, 404 Monitor, Links) shows its settings as the last
**Settings** tab of that screen. Modules are switched on and off in **Soft SEO → Dashboard**. Per-object values are
in the **SEO box** of the editor — posts, pages, custom post types, categories, tags and custom taxonomies (tabs
General, Advanced, Social, Schema) — and in the Soft SEO card of the user profile.

## Modules

A module **runs** when it is enabled (Dashboard, else its default), available (its plugin present) and every module
it depends on runs.

| Module | Default | What it does |
|---|---|---|
| `schema` | on | JSON-LD: default types, own schemas, templates; the schema map for AI agents |
| `sitemap` | on | XML and HTML sitemaps |
| `robots_txt`, `llms_txt` | off | the robots.txt editor with AI-crawler rules, llms.txt |
| `redirections` | off | redirect rules, automatic redirects of changed addresses, the redirect field of the SEO box |
| `404_monitor` | off | the log of missing pages |
| `links` | off | the link index, broken links, orphans, URL replacement |
| `url_aliases` | off | one page at several addresses, a primary address, separate pages |
| `image_seo` | off | alt, title and caption filled in on output, overlays on social images |
| `acf` | off | custom fields in templates and in the sitemap (needs Advanced Custom Fields) |
| `data_export` | off | Export for analysis: the bundle, Apply changes, Apply links |

Trust the bundle's `environment.modules`, not this table: it says what runs on the site and why something does not
(`unavailable`).

**Coexistence mode.** While Yoast, Rank Math, AIOSEO, SEOPress or The SEO Framework is active (or General →
Site output is off), Soft SEO prints **nothing** on the frontend: no title, meta, canonical, schema,
sitemaps, robots.txt, redirects (`environment.frontend_enabled = false`). Exceptions that work anyway: the
addresses of URL Aliases, the 404 Monitor's log, hidden shortcodes. The bundle's `effective` values
then describe what Soft SEO *will* print after the switch, not what the site prints now.

## Page types

The frontend picks one context per request, in this order: search, 404, front page, posts page, singular,
author, date, term, post-type archive.

## Title

1. **Own value:** SEO box → General → title (`meta.title`).
2. Else the **template** of the page type (Titles & Meta):
   - post / page / custom post: `{Type} (post type)` → title template (`pt_{type}_title`, default
     `%title% %page% %sep% %sitename%`);
   - term: `{Taxonomy} (taxonomy)` (`tax_{tax}_title`, default `%term% Archives %page% %sep% %sitename%`);
   - author archive: Authors (`author_archive_title`); post-type archive: `pt_{type}_archive_title`;
     date archive, search, 404: Misc pages; front page with the latest posts: Homepage (`homepage_title`, default
     `%sitename% %page% %sep% %sitedesc%`).
     A **static front page and the posts page are ordinary pages**: their own SEO box and the Pages template
     decide, not the Homepage section.
3. Polylang translates templates per language (Languages → Translations, group `soft-seo`) on the frontend.
4. Variables are replaced; unknown `%vars%` vanish; doubled separators and a trailing `%sep%` are removed.
5. Cleanup: tags stripped, whitespace collapsed, optional Capitalize titles. **Nothing is truncated.**
6. An empty result keeps WordPress' own title.
7. A theme without `title-tag` support that prints its own `<title>` keeps it unless Titles & Meta → Global →
   **Force rewrite titles** (off by default) is on — then the live page and the bundle's title differ.

`%sitename%` = Titles & Meta → Global → Website name; the WordPress Site Title while that field is empty or "Website
name in titles" is off. The brand in titles comes from the template; an own title that wants the brand must contain
` %sep% %sitename%` itself — Soft SEO does not append it to own titles.

## Description

Singular: own description → else the saved **excerpt** (when present and the post is not password
protected) → else the type's template (`pt_{type}_description`, default `%excerpt%`). A saved excerpt is used
**in full** (descriptions are never truncated; variables inside it are replaced); only an excerpt generated
from the content (`%excerpt%` without a saved one) is cut to 160 characters. Terms: own → `tax_{tax}_description` (default
`%term_description%`). Front page with latest posts: `homepage_description`, else the tagline. Search and 404
have none. An empty result prints no description tag.

Social (Open Graph, X): Social tab values → Facebook values for X when "use Facebook" is set → Homepage social
fields on a latest-posts front page → the resolved title / description. Image: Social tab → featured image →
the first local image of the content → (author archive: the avatar) → Titles & Meta → Social → Open Graph
image → only then the Homepage social image (so a global Open Graph image hides the Homepage one) → filter
`soft_seo/social/image` (Image SEO overlays).

## Robots

1. The context's robots: own meta (`meta.robots`) → the type's robots when its "custom robots" switch is on
   → else nothing.
2. Invalid directives dropped; nothing left → Global → Robots meta defaults (`index, follow`).
3. **Pairs are completed:** a list without `index` / `noindex` gets `index`, without `follow` / `nofollow` gets
   `follow`. So a stored `["nofollow"]` means `index, nofollow`.
4. Request rules: search page (Noindex search results, on by default), paginated archives (Noindex archive
   subpages, off), paginated posts (off), password-protected posts (Noindex password-protected pages, on) →
   noindex. Every 404 is noindex.
5. Filters (`soft_seo/robots`) of the theme or another plugin.
6. WordPress' "Discourage search engines" (`blog_public = 0`) adds `noindex, nofollow` to the printed robots
   tag **only**: canonical, JSON-LD and sitemaps stay. Treat `blog_public = 0` on a live site as the first problem.

Terms (categories, tags, custom taxonomies): own / taxonomy robots win; otherwise an **empty term** (no posts, and
none in its child terms) is noindex while Noindex empty term archives is on (default on). Authors: Noindex authors without posts (off), Authors robots. Advanced robots
(`max-snippet`, `max-video-preview`, `max-image-preview`) are printed only on indexable, snippet-allowed
pages.

**A page that Soft SEO's own robots make noindex (steps 1–5) prints no canonical, no prev / next and no
JSON-LD.**

## Canonical

Singular: own canonical (SEO box → Advanced) else the permalink (+ `/N/` for `<!--nextpage-->` pages).
Term: own else the term link (+ `/page/N/`). Static front page: own else the language's home URL. Author,
post-type and date archives: their link, no override. Search / 404: none. URL Aliases: a *primary* alias
changes the permalink itself (canonical, sitemap, schema follow; other URLs 301 to it); a *separate page*
alias (one URL, `own_page`) prints its own URL as canonical.

## Sitemap

`sitemap_index.xml` (Sitemap module, on by default) lists, per post type / taxonomy switched on in Sitemap
settings (post types on except attachments; among taxonomies only Categories by default — tags and custom
taxonomies are switched on there):
published posts **except** password-protected ones, SEO-box opt-outs, noindex ones (own or type), IDs in
Exclude posts, and posts whose own canonical differs from the permalink; terms that are indexable and whose own
canonical (if any) is their own link; authors when the authors sitemap is on. While Redirections runs, what
Soft SEO itself redirects is left out too: a redirect or 410 / 451 in the SEO box,
a URL an active Redirections rule matches (`sitemap_reason` `redirect`). The static front page is listed at
each language's home only where that language has a published translation of it. Attachments are left out
while Redirect attachment pages to their post is on (General → Links, default on). `additional-sitemap.xml`
lists the setting Additional URLs and what the filter `soft_seo/sitemap/additional_urls` adds, `alias-sitemap.xml`
the separate pages of URL Aliases. A language switched off in Polylang is left out. Served from cache, rebuilt on
content and rule changes.

The lists come from the stored meta and the settings. They **do not** drop a page that the theme or the server
redirects, or that is noindex only through a filter — such pages stay in the sitemap (checks
`sitemap_lists_redirect`, `sitemap_lists_noindex`). Exclude them in the SEO box, or have the theme filter
`soft_seo/sitemap/posts_sql`.

## Redirects that always happen

- Date archives → home (Misc pages → Disable date archives, **on by default**).
- Author archives → home when Disable author archives is on.
- Attachment pages → their parent post (or the file) while Redirect attachment pages to their post is on
  (default on).
- SEO box → Advanced → redirect (301 / 302 / 307, or 410 / 451 with the 404 template) — only while the
  Redirections module runs.
- Redirections rules (one indexed query per request, before WordPress routes).

## Schema (JSON-LD)

One `@graph` per page, only while the Schema module runs, output is on, and Soft SEO's robots make the page
indexable. Order:

1. FAQ / HowTo nodes from the content (`[soft_seo_faq]`, `[soft_seo_howto]`, Rank Math / Yoast blocks of migrated posts);
2. the object's own entities (SEO box → Schema; a card can be switched off on the page) — **or, when it has
   none (not even a disabled one)**, the **default schema** of the post type (Titles & Meta → `{Type}` →
   Default schema type for {Type} + Article type for {Type}: Posts default to Article / BlogPosting, other types
   to none), unless `default` is switched off on the page;
3. **Schema Templates** whose conditions match (include / exclude). A template of the page's main entity
   **replaces the default schema**: one of the default's own type, or one of
   another main type (Product, SoftwareApplication, WebApplication …) included by post type, post or front page.
   FAQPage, HowTo, VideoObject, ClaimReview, Person, Organization and other accompanying types, and templates
   for the whole site or all single pages, are added on top. The page's own entities never give way;
4. context nodes (WebSite, WebPage of the right subtype, BreadcrumbList when the trail has 2+ items and
   General → Breadcrumbs → Enable breadcrumbs is on, the publisher);
5. template **inserts** (fields merged into a node of a given `@type`), one FAQPage per page, the filter
   `soft_seo/json_ld`, then the slim publisher and the date switches.

Publisher: Titles & Meta → Knowledge graph: Organization (name, logo, contact, profiles → `sameAs`) or Person,
`@id` `{home}#organization` / `#person`. On multisite each site has its own publisher and `@id`, unless Network
Admin → Soft SEO → Network settings gives every site one Organization. "Full details on the homepage only" slims it
elsewhere. Terms get no default schema. "No schema" on a page (and a
password-protected post) prints only the context nodes. Pasted "Write your own JSON-LD" drops any node
without `@type`.

## Stored data

Per object (post / term / user meta, `_soft_seo_{field}`): a missing key means **inherit**. Only changed
fields are saved; toggles store `'1'` / `''`. With Polylang an author archive's title and description exist per
language (`_soft_seo_title_fr`; the plain key is the default language's); the bundle holds the default
language's only, and a language without its own text prints the author archive template.

Settings: one array option per group (`soft_seo_general`, `soft_seo_titles`, `soft_seo_{module}`); only
values that differ from the defaults are stored; Polylang may translate some per language. Post-type keys are
`pt_{type}_*` (title, description, robots, custom_robots, advanced_robots, archive_title / description,
default_schema, default_article_type, show_date, add_meta_box = SEO box on/off, primary_taxonomy), taxonomy
keys `tax_{tax}_*`.

Important defaults: separator `-`; robots `index, follow`; max-snippet −1, max-image-preview large;
Noindex empty term archives on; Disable date archives on (they redirect); Noindex search results on;
Noindex password-protected pages on; Redirect attachment pages to their post on; strip category base off;
Enable breadcrumbs on; Force rewrite titles off.

**Hidden shortcodes** (`general.hidden_shortcodes`, one tag per line): shortcodes of removed plugins that would
show as text; each listed tag nobody registers prints nothing (an enclosing one prints its content), the content
is not changed, also in coexistence mode. Recommend it when pages show shortcodes as text and the plugin is not
coming back (the content still holds the tags: a cleanup is a content edit).

**Image texts** live in the media library item: alt (`_wp_attachment_image_alt`), title, caption, description.
The block and classic editors copy the alt into the post's HTML **when the image is inserted**, so a later fix
in the library does not reach those `<img>` tags by itself. Image SEO (`image_seo`, off by default) fills an
empty alt on output: first from the library (`library_alt`, default on, only images with the `wp-image-N`
class), then from its template (`add_alt` + `alt_format`, default `%imagefilename%`); images marked decorative
(`role="presentation"`, `aria-hidden="true"`) stay empty; nothing is written to the database. Featured images,
galleries and WPBakery's single image print the library's alt themselves. In coexistence mode Image SEO prints
nothing.

## Variables

| Group | Variables |
|---|---|
| Basic | `%sep%` `%sitename%` `%sitedesc%` `%currentdate%` `%currentday%` `%currentmonth%` `%currentyear%` `%currenttime(fmt)%` `%search_query%` `%filename%` `%org_name%` `%org_logo%` `%org_url%` |
| Post | `%title%` `%parent_title%` `%excerpt%` `%excerpt_only%` `%seo_title%` `%seo_description%` `%url%` `%post_thumbnail%` `%date(fmt)%` `%modified(fmt)%` `%category%` `%categories%` `%tag%` `%tags%` `%primary_taxonomy_terms%` |
| Term | `%term%` `%term_description%` `%customterm(tax)%` `%customterm_desc(tax)%` |
| Author | `%userid%` `%name%` `%post_author%` `%user_description%` |
| Advanced | `%id%` `%focuskw%` `%keywords%` `%customfield(name)%` `%page%` `%pagenumber%` `%pagetotal%` `%pt_single%` `%pt_plural%` `%randomword(a\|b)%` |
| Modules | `%url_part(n)%` `%page_url%` (URL Aliases), `%acf(name)%` (ACF), `%imagealt%` `%imagetitle%` `%imagefilename%` (Image SEO) |

A theme can register more (`soft_seo_register_variable()`). `%page%` is empty on page 1.

## Languages (Polylang)

Each language is its own set of posts and terms linked as translations. Soft SEO meta is copied **once** when
a translation is created and never synchronized — after that each translation is edited on its own (so
translations drift: own titles in the wrong language, missing descriptions). Templates are translated per
language in Languages → Translations. Soft SEO prints no hreflang (the theme or Polylang does). Sitemaps list
every language that is switched on.

## Multisite

Every site has its own settings, modules, tables, schema publisher and sitemaps. Consistency across sites is
the admin's job: Network Admin → Soft SEO → **Copy settings** (plugin network-active; each target is checked first
and saves a backup) or `wp soft-seo network rollout --from=1 --to=2,3 --groups=titles,sitemap --dry-run`, else
export from one site and import on the others (Tools → Backup & transfer); then fix the per-language texts
(`compare_sites.py` shows the drift).

## Hooks a theme uses

`soft_seo/title`, `soft_seo/description`, `soft_seo/robots`, `soft_seo/canonical`, `soft_seo/json_ld`
(the whole graph, the only way to context nodes), `soft_seo/schema/entity` (SEO-box and template entities,
non-Article defaults), `soft_seo/schema/article` (the default Article), `soft_seo/schema/person` (the author),
`soft_seo/context`, `soft_seo/breadcrumbs/trail` (skipped while breadcrumbs are off), `soft_seo/social/image`,
`soft_seo/sitemap/posts_sql` (the post sitemap lists; `soft_seo/indexable/post` does **not** reach them — it
covers single-object checks such as llms.txt and the schema map); variables through
`soft_seo_register_variable()`. A theme that hooked into Yoast's `wpseo_*` filters needs the equivalent
Soft SEO filter, otherwise its SEO code silently does nothing.
