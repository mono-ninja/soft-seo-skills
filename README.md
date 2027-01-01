# Soft SEO skills

Skills for AI agents that work with **Soft SEO**, an SEO plugin for WordPress. You export the SEO data of your site as one
ZIP, an agent with these skills analyzes it, and you import the fixes back — after you have seen every change.

| Skill | What it does | You give it | You get |
|---|---|---|---|
| [`soft-seo-analyst`](skills/soft-seo-analyst/) | analyzes a site that runs Soft SEO | the ZIP of *Export for analysis* | a report with an action plan, and files Soft SEO imports: `changes.csv`, `links.csv`, `redirects.csv`, settings, `robots.txt`, `llms.txt`, JSON-LD |
| [`soft-seo-setup`](skills/soft-seo-setup/) | chooses the plugin settings for a site | the site's address and topic | a settings file for *Tools → Backup & transfer*, with a reason for each choice |

## What the analysis finds

- **Titles and descriptions** that are missing, too long, too short or repeated — of posts, pages, custom post types,
  categories, tags and custom taxonomies.
- **Archives**: thin or empty categories and tags, and what to do with each: write an intro, merge, or noindex.
- **Indexing**: pages closed to search by mistake, canonicals that point elsewhere, sitemap entries that should not be there.
- **Links**: orphan pages, broken links, links through redirects; the sentences where a new internal link fits.
- **Missing pages and redirects**: 404s without a rule, chains, loops.
- **Images** without alt text. The agent looks at each picture and writes the alt text, title and description.
- **Schema, languages, several sites**: page types without schema, missing translations, settings that differ between sites.

The checks are scripts, so the numbers are counted, not guessed. Every import file is checked against your export before you
get it, and Soft SEO checks it again before anything changes.

## How it works

1. In WordPress: **Soft SEO → Dashboard**, switch on **Export for analysis**. Switch on **Links**, **Redirections** and
   **404 Monitor** too and give them a few days: the export takes in what the running modules have collected.
2. **Soft SEO → Tools → Export for analysis**: choose the parts. Tick *Include the text of every post* when you want
   suggestions for internal links or for the content itself. **Export**, then **Download ZIP**.
3. Give the ZIP to your agent and ask, for example: *"Analyze this Soft SEO export. Write a report with an action plan and
   the import files."*
4. Read the report. Apply what you agree with:

   | File | Where in WordPress |
   |---|---|
   | `changes.csv` — titles, descriptions, robots, canonicals, image texts | Soft SEO → Tools → Export for analysis → **Apply changes** |
   | `links.csv` — internal links | the same screen → **Apply links** |
   | `redirects.csv` | Soft SEO → Redirections → **Import & export** |
   | the settings JSON | Soft SEO → Tools → **Backup & transfer** → Import |

   *Apply changes* and *Apply links* show every row first, skip a row whose value has changed since the export, and give you
   an undo file. Settings are backed up before an import. Export your redirects before you import new ones.

With WP-CLI: `wp soft-seo export run --zip --content`, then `wp soft-seo export apply changes.csv --dry-run`.

## Install

You need Soft SEO on the site, and Python 3.9 or newer where the agent runs (the Claude apps have it).

### Claude Code

```
/plugin marketplace add mono-ninja/soft-seo-skills
/plugin install soft-seo@soft-seo-skills
```

Then ask in your own words, or type `/soft-seo:soft-seo-analyst`. To update later: `/plugin` → *Marketplaces* →
soft-seo-skills → *Update marketplace*; auto-update is switched on in the same menu.

### Claude apps (claude.ai, desktop)

1. Download `soft-seo-analyst.zip` (and `soft-seo-setup.zip`) from the
   [latest release](https://github.com/mono-ninja/soft-seo-skills/releases/latest).
2. In Claude switch on *Settings → Capabilities → Code execution and file creation*.
3. Open *Plugins* in the sidebar → *Add* → *Upload plugin* and choose the ZIP. (With the older menu: *Customize → Skills →
   + → Create skill → Upload a skill*.)
4. Attach the export ZIP to a new chat and ask for the analysis.

Anthropic's guide: [Use skills in Claude](https://support.claude.com/en/articles/12512180-using-skills-in-claude).

### Codex, OpenCode and other agents

The skills follow the open [Agent Skills](https://agentskills.io) format: copy the folders from `skills/` to the place your
agent reads.

```bash
git clone https://github.com/mono-ninja/soft-seo-skills.git
mkdir -p ~/.agents/skills && cp -R soft-seo-skills/skills/* ~/.agents/skills/     # Codex
mkdir -p ~/.claude/skills && cp -R soft-seo-skills/skills/* ~/.claude/skills/     # Claude Code without the plugin, OpenCode
```

## Your data

- The plugin sends nothing anywhere: it writes the ZIP on your site, and you download it. The file on the server is deleted
  after the download, or after an hour.
- Left out: the e-mail addresses and logins of your users, IP addresses, user agents, keys. In the ZIP: your settings,
  titles, descriptions, page addresses, links, image texts, the authors' public names, and — when you ticked it — the text
  of every post of the chosen statuses, with any contacts written there.
- What you give to an agent goes to the AI service behind it. Check that this fits your rules, above all for unpublished
  content.
- The skills change nothing on your site. You import the files.

## For maintainers

```
.claude-plugin/          the manifests that make this repository an installable Claude Code plugin
skills/soft-seo-analyst/ SKILL.md, reference/, scripts/, tests/
skills/soft-seo-setup/   SKILL.md, reference/, scripts/, tests/
```

```bash
python3 -m unittest discover -s skills/soft-seo-analyst/tests
python3 -m unittest discover -s skills/soft-seo-setup/tests
claude plugin validate . --strict
```

The scripts use the Python standard library only. When the plugin changes its export format or its settings, update
`scripts/spec.py` and `reference/bundle.md` of the analyst, regenerate the settings catalog
([how](skills/soft-seo-setup/README.md#keeping-it-current)), and raise `version` in `.claude-plugin/plugin.json`.

## License

[GPL-3.0-or-later](LICENSE), as the plugin.
