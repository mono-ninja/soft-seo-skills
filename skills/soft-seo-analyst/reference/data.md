# The data Soft SEO collects

Three modules collect data of their own: **Links** reads the site's own pages, **Redirections** counts what its rules
serve, the **404 Monitor** logs missing addresses. Read the section of a source before you use a number from it: each
has traps that turn a correct-looking calculation into a wrong conclusion.

None of them is search data: the bundle has no clicks, impressions, positions, visits or keyword volumes.

## Links (module `links`)

The index is built from each published post's **rendered** content (page builders expanded), in the
background — only post types with the SEO box on (`pt_{type}_add_meta_box`). Posts of other types are
neither sources nor targets; terms, menus and widgets are not indexed. So `links.in` is a lower bound.

- `links.out` = internal link rows, `links.external` = external ones (not de-duplicated); `links.in` =
  **distinct other posts** linking to this one. Only `type = link` rows count (not images, frames, media).
- Internal = the site's own host, plus the hosts of the Links setting `site_hosts` ("Other addresses of
  this site": a staging copy's production domain, an old domain). Links to those count as internal and
  lead to their posts; on a staging copy without it, absolute links to production count as external.
- **Orphan** = indexed (`links.indexed` set) and `links.in = 0`. A post not indexed yet is unknown, not an
  orphan. The static front page, the page of posts and their translations never are (the plugin leaves
  them out of its orphan lists and filter too): the address and every page's header lead to them.
- `links/status.csv`: link checks (internal resolved locally, external only while "Check external links" is on),
  with redirect hops and final URLs. `pending` = not checked yet, `unknown` = no clear answer (a server that refuses
  automatic requests): neither is broken.

## Redirections (module `redirections`)

`hits` and `last_accessed` of an imported rule continue the counter of the plugin it came from (Rank Math,
Redirection). Many rules sharing one `created` minute and `last_accessed` dates before it mean exactly that: `hits`
covers the old plugin's whole life, not the days since the import — never divide it by those days or call it recent
traffic (years of hits look like a few days of traffic). What Soft SEO itself served is known only as "fired since":
rules whose `last_accessed` is after the import. There are no per-day counts.

## 404 Monitor (module `404_monitor`)

One row per requested path with hits and the last time; referrer and user agent only in advanced mode (the
export keeps the referrer host only). Hits are requests of visitors and crawlers — the plugin's own link checks are
not counted. A path that is no UTF-8 (an old Latin-1 / Windows-1251 link) keeps those bytes percent-encoded
(`/%F2%E5%F1%F2`); a 404 of the home path is its query (`/?p=123`). The log runs while another SEO plugin prints the
head too, and keeps at most 1000 URLs by default — cut hourly, URLs hit again in the last 30 days kept longest — so it
is not a complete 404 history. Bots and scanners fill it with paths like `/wp-login.php`, `/.env` — those need no
redirect; pages of an old site (`/about.html`, `/page.php?id=5`) often do.

## Joining

Everything joins on the **object key** (`post:12`, `term:7`, `user:3`, `attachment:5`): content records,
`links/links.csv` `source` / `target`, `redirections/hits.csv` `object`, `media/uses.csv` `object` / `attachment`.
Translation groups: `content.translations`. `404/log.csv` and the sources of `redirections/redirects.csv` are paths:
compare them with the path of `url` in the content records, decoded, with and without the trailing slash. Data the user
adds (a Search Console export, analytics) joins by URL the same way — state its period next to every number.
