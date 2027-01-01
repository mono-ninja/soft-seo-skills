# Choosing the settings

What to set for a site, and why. Keys are those of `settings.md`; check a key there before you use it.
Write a key only when its value should differ from the default — the defaults are deliberate, and a
shorter file is easier for the admin to review on the check screen.

## Contents

- [Defaults you normally keep](#defaults-you-normally-keep)
- [Always decide](#always-decide)
- [Modules](#modules)
- [By site type](#by-site-type)
- [Questions worth asking](#questions-worth-asking)
- [Manual steps after the import](#manual-steps-after-the-import)

## Defaults you normally keep

These are already right for most sites; write them only for a reason the user gave:

| Key | Default | Why it is fine |
|---|---|---|
| `general.frontend_output` | `auto` | Soft SEO stays silent while Yoast, Rank Math, AIOSEO, SEOPress or The SEO Framework is active, so a site never prints two sets of tags. `off` only to prepare settings before a switch-over the user schedules |
| `general.attachment_redirect_urls` | `true` | attachment pages are thin duplicates |
| `general.add_ugc_to_comments`, `remove_replytocom` | `true` | standard hygiene |
| `titles.robots_global` | `["index","follow"]` | — |
| `titles.advanced_robots_global` | no snippet / image / video limits | larger snippets and images in results |
| `titles.noindex_empty_taxonomies` | `true` | empty archives are thin |
| `titles.disable_date_archives` | `true` | date archives duplicate the blog |
| `titles.noindex_search` | `true` | search results are thin and endless |
| `titles.noindex_password_protected` | `true` | — |
| `sitemap.*` | on, 200 links per file, images on; every post type in except attachments; of the taxonomies only `category` | tags and custom taxonomies join the sitemap only when you switch them on (`tax_{taxonomy}_sitemap: true`) |
| `redirections.fallback` | `default` (show the 404) | redirecting every 404 to the homepage makes "soft 404s" that Google ignores |

## Always decide

| Decision | Keys | How to decide |
|---|---|---|
| Brand in titles | `titles.website_name`, `titles.title_separator` | `website_name` = the brand as people search for it ("Example", not "Online tools - Example" when the Site Title is a slogan). Separator: keep the one the site's `<title>` shows today (`-`, `–`, `—`, `»`, `\|`, `•`), so titles do not all change at once |
| Who publishes | `titles.knowledgegraph_type`, `organization_name` / `person_name`, contacts, profiles | A company or product → `organization`; a personal blog or portfolio → `person`. Contacts (`organization_phone`, `organization_email`) only when they are already public on the site. Profiles (`facebook_url`, `linkedin_url`, `youtube_url`, `instagram_url`, `pinterest_url`, `wikipedia_url`, `additional_profiles` — one URL per line; `twitter_username` without @) from the site's footer or its current JSON-LD `sameAs` |
| What each content type is | `titles.pt_{post_type}_default_schema`, `pt_{post_type}_default_article_type` | Blog posts → `article` + `BlogPosting`; a news site → `NewsArticle`; a custom type of products → `product` (price and availability are filled in per page or by a schema template; next to a shop plugin that prints its own Product schema leave it `off`); service pages → `service`; job ads → `job_posting`; recipes → `recipe`; course pages → `course`; event pages → `event`; tools or apps → `software`. Pages stay `off` unless they are all one kind |
| Dates in results | `titles.pt_{post_type}_show_date` | `false` for evergreen pages (tools, calculators, landing pages, docs that are kept current): Google then has fewer reasons to print an old date. Keep `true` for news and blog posts |
| Author archives | `titles.disable_author_archives`, `noindex_author_noposts`, `sitemap.authors_sitemap` | One author → `disable_author_archives: true` (pages redirect home) and `authors_sitemap: false`. Several real authors with bios → keep them, `noindex_author_noposts: true` |
| Tags and other taxonomies | `titles.tax_{taxonomy}_custom_robots` + `tax_{taxonomy}_robots`, `sitemap.tax_{taxonomy}_sitemap` | Tags used as loose keywords (many, few posts each) → `tax_post_tag_custom_robots: true`, `tax_post_tag_robots: ["noindex","follow"]` (they are already out of the sitemap). Curated tags or a custom taxonomy whose archives are real landing pages (genres, brands, product categories, topics) → keep them indexable, give them a title template of their own (`tax_{taxonomy}_title`) and add them to the sitemap with `tax_{taxonomy}_sitemap: true`. Empty terms are noindex by default |
| Utility post types | `sitemap.pt_{type}_sitemap`, `titles.pt_{type}_add_meta_box` | Public types that are not content (popups, widgets, builder templates, internal records) → `pt_{type}_sitemap: false`; the SEO box can stay |

## Modules

`groups.modules` takes `id: true / false`. The plugin switches them in dependency order. Recommend by what
the site needs, and say why in the summary:

| Module | Recommend when | Notes |
|---|---|---|
| `redirections` | almost always | `auto_redirect` (default on) redirects old URLs when a slug changes — the usual way sites lose rankings |
| `404_monitor` | almost always | `mode: simple` is enough; it shows broken inbound links to fix with redirects |
| `links` | content sites with many internal links | background index of internal links: orphans, broken links, redirect chains. `links.external: true` only when external link rot matters (it makes requests) |
| `robots_txt` | the site needs its own rules or an AI-crawler policy | `content` empty = WordPress' default text. To keep rules the site serves today, copy them into `content` as they are; `Sitemap:` lines may stay (the plugin adds its own only when there is none). If today's file is a **physical** `robots.txt` (comments or rules WordPress does not write), the plugin's editor is locked while that file exists — say so: the admin deletes the file after the import, or keeps it and leaves `content` out. Set `ai_crawlers` (below) |
| `llms_txt` | sites that want to be read and cited by AI assistants | `mode: auto`, the main content types in `post_types`, a one-or-two-sentence `summary`, key pages in `extra_content` (Markdown links) |
| `data_export` | someone will analyze the site with an AI agent or export its SEO data | no settings; the skill soft-seo-analyst reads its ZIP |
| `acf` | ACF runs there and its fields should reach titles, schema or the sitemap | no settings; `%acf(field)%` |
| `image_seo` | many images lack alt text | `library_alt` (default on) prints the media library's alt where the page has none; `add_alt: true` with an `alt_format` such as `%imagetitle%` fills what is still empty from a template. Nothing is written to the database |
| `url_aliases` | only for a known need (one page at several URLs, a migration from Mapping Multiple URLs) | never by default |
| `schema`, `sitemap` | on by default | switch off only for a reason |

**AI crawlers** (`robots_txt.ai_crawlers`) is a business decision — ask:
`allow` (default: visible to AI search and training), `training` (blocks training crawlers such as GPTBot and
Google-Extended, keeps AI search and assistants), `all` (blocks every known AI crawler — also AI search
visibility). A SaaS or product that wants to be recommended by assistants usually keeps `allow`; a publisher
whose text is the product often picks `training`.

## By site type

Starting points, to adapt to what you found:

- **SaaS / product site** — organization with logo (manual step), profiles, contact if public; pages
  `show_date: false`; posts `BlogPosting`; modules: `redirections`, `404_monitor`, `llms_txt` (summary of the
  product, pricing / docs / contact in `extra_content`), `links`; `robots_txt` if they choose an AI policy.
- **Blog or magazine** — `BlogPosting` (or `NewsArticle` for news), dates on; decide authors and tags;
  `links` for orphans and broken links; `image_seo` if alt texts are missing.
- **Catalogue or directory** (custom post types and taxonomies: books and genres, places and regions) — the
  taxonomy archives are the landing pages: a title template with the words people search for, the
  taxonomies in the sitemap, the type's default schema; `acf` when the facts live in custom fields.
- **Tool or calculator site** — the tool pages' type: `software` default schema where they are
  apps, `show_date: false`; categories indexable, thin tags noindexed; titles that carry the task
  ("%title% %sep% %sitename%" is fine; avoid slogans).
- **Local business** — organization with phone and e-mail in the knowledge graph, `service` as the default schema
  of service pages, a contact page as a manual step.
- **Shop** — title and description templates for products and product categories, `pt_product_show_date: false`,
  the product taxonomies people search for in the sitemap; cart, checkout and account pages → noindex in their SEO
  box (a manual step). Product schema: leave it to the shop plugin when it prints one.
- **Multilingual (Polylang)** — the file holds the default language; per-language titles and descriptions
  are translated in Languages → Translations (group `soft-seo`). Say so.
- **Multisite network** — one file per site, each with its own `site`.

Title and description templates (`pt_{type}_title`, `pt_{type}_description`, `tax_{tax}_title`,
`homepage_title`): the defaults (`%title% %page% %sep% %sitename%`, `%excerpt%`, `%term% Archives %page%
%sep% %sitename%`) are sound. Change them for a reason — drop "Archives" from term titles
(`%term% %page% %sep% %sitename%`), or a shorter brand. `homepage_*` matters only when the front page shows
the latest posts; a static front page uses its own SEO box. Use only variables from `settings.md` →
Variables; an unknown one prints nothing.

## Questions worth asking

Ask only what you could not find and what changes the file, in one batch, each with your recommendation so
the user can just confirm. Typical ones:

1. Organization or person, and the exact brand name (when the site is ambiguous).
2. Which optional modules they want (404 log, link index, llms.txt, image texts, export for analysis).
3. The AI-crawler policy (allow / block training / block all).
4. For a blog: one author or several; tags curated or loose.
5. Contacts and profiles to publish, when the site does not show them.
6. Whether the site already runs another SEO plugin they will import from first (then the file is only the
   difference — see SKILL.md).

Do not ask what the defaults already answer well, or what only the site can tell (IDs).

## Manual steps after the import

List what the file cannot carry, as a checklist for the admin:

- the logo (Titles & Meta → Knowledge graph), the default sharing image (Titles & Meta → Social);
- About and Contact pages (Knowledge graph), the HTML sitemap page if used;
- sitemap exclusions of single posts (each post's SEO box → Advanced is easier than IDs);
- verification codes for Google / Bing, unless the user gave them (`general.google_verify`, `bing_verify`);
- per-language titles in Polylang (Languages → Translations, group `soft-seo`);
- titles and descriptions of the most important categories, tags and other terms (their SEO boxes) — templates give
  every term the same sentence;
- submitting `sitemap_index.xml` in Google Search Console and Bing Webmaster Tools.
