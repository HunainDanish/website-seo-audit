# Website SEO audit

![cover](assets/cover.png)

Run a real technical SEO audit on any website - crawls the site, checks every page for broken links, missing or duplicate titles and meta descriptions, H1s, canonicals, noindex, image alt text, slow or heavy pages, thin content, mobile viewport, HTTPS and mixed content, robots.txt and sitemap, Open Graph and structured data, plus optional Google PageSpeed scores - then writes a prioritised fix list with exact URLs and ready-to-paste fixes. Use when the user asks for an SEO audit, site health check, why their site doesn't rank, or a client SEO report.

An agent skill in the open **SKILL.md** format. It works with Claude Code, Codex CLI, Cursor, Gemini CLI, VS Code Copilot and other agents that load skills.

## Install

**Claude Code** (personal skills folder):

```bash
git clone https://github.com/HunainDanish/website-seo-audit.git ~/.claude/skills/website-seo-audit
```

Windows (PowerShell):

```powershell
git clone https://github.com/HunainDanish/website-seo-audit.git "$env:USERPROFILE\.claude\skills\website-seo-audit"
```

Other agents: copy this folder into the agent's skills directory. Then just ask your agent for the task; it loads the skill when it fits.

Also on the Agensi marketplace: https://www.agensi.io/creators/hunain-danish

## What's inside

- `SKILL.md` - the instructions your agent follows
- `scripts/seo_audit.py` - crawls a site and writes a prioritised technical-SEO report (needs requests and beautifulsoup4)

## Author

Hunain Danish - Full-stack & AI engineer. [LinkedIn](https://www.linkedin.com/in/hunaindanish) · [Portfolio](https://hunain-danish.vercel.app)

## License

MIT
