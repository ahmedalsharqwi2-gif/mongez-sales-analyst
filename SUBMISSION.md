# Submission pack — Mongez Sales Analyst

Everything needed to publish the plugin, prepared and ready. Nothing has been submitted anywhere.

## 1. The required shape, from the official sources

| Question | Answer | Source |
|---|---|---|
| Is the plugin an MCP server? | Yes. A plugin is a bundle; the tool itself is an **MCP server** over **stdio**, declared in `mcp.json` at the plugin root. | docs.grok.com → Plugins reference (MCP servers); agent-plugins.org → MCP runtime |
| Which plugin formats load? | Two: **Agent Plugins** (open standard, root `plugin.json`, components: skills + MCP servers) and **Grok Build Plugins** (`.cursor-plugin/plugin.json`, adds rules, agents, commands, hooks, variables). A spec-conformant Agent Plugin loads in Grok Build unchanged. | docs.grok.com → Plugins reference |
| Protocol / schema | JSON-RPC 2.0 MCP over stdio, newline-delimited. Manifest schema `agent-plugins.org/schemas/1.1.0/plugin.schema.json`, MCP schema `.../1.1.0/mcp.schema.json`. | agent-plugins.org/schemas |
| Transports allowed | `stdio`, `streamable-http`, legacy `sse`. A client must support at least one of stdio / streamable-http. | agent-plugins.org → MCP runtime |
| Path variables | Agent Plugins expands `${PLUGIN_ROOT}` / `${PLUGIN_DATA}`; Grok Build expands `${CURSOR_PLUGIN_ROOT}` / `${CLAUDE_PLUGIN_ROOT}` and does **not** expand `${PLUGIN_ROOT}`. Both expand in `args`, `env`, `cwd`. | docs.grok.com → Plugins reference; agent-plugins.org → MCP runtime |
| Permissions | The plugin declares no secrets. Grok Build shows plugin MCP servers as `plugin-<plugin>-<server>` in approval prompts (here: `plugin-mongez-sales-analyst-mongez`). Variables exist for tokens but this plugin needs none. | docs.grok.com → Plugins reference |
| Submission route A | `grok.com/marketplace/submit-a-plugin`: an MCP server URL **or a public GitHub repo**, logo URL (square SVG/PNG), website, what it does, where to list (Grok – coming soon / Grok Bot / Cursor), how to test, a "tested locally and in the app" checkbox, Publisher Terms. Reviewed before listing. | grok.com/marketplace/submit-a-plugin |
| Submission route B | PR to `xai-org/plugin-marketplace`: one entry in `.grok-plugin/marketplace.json`, remote source pinned to a **full 40-char commit SHA**, `python3 scripts/validate-catalog.py`, regenerated index, then code-owner review. Brand-scoped `keywords`/`domains` only. | github.com/xai-org/plugin-marketplace → CONTRIBUTING.md |
| Security review | Rejects RCE (`curl \| bash`, `eval` of remote content, postinstall fetches), secret exfiltration, over-broad hooks/MCP scope, obfuscated payloads, prompt injection in `SKILL.md`. This plugin: one scoped read-only tool, stdlib only, no network, no secrets, no hooks. | same CONTRIBUTING.md |
| Marketplace requirements | Every listed plugin is open source, distributed as a Git repo, manually reviewed, re-reviewed on every update. | docs.grok.com → How do I install and publish plugins |

## 2. Listing copy (ready to paste)

**Name:** Mongez Sales Analyst (منجز)

**One line (EN):** Turn a shop's Excel or CSV sales file into an analysis, a report and a weekly action plan — in Arabic and English, on your own machine.

**One line (AR):** حوّل ملف مبيعات المحل (Excel أو CSV) لتحليل وتقرير وخطة أسبوعية — بالعربي والإنجليزي، وعلى جهازك.

**Description (EN):**
> Point your agent at a sales export and ask what to do next week. Mongez Sales Analyst reads the file and returns revenue, units, top products, slow movers, the 7-day trend, the strongest and weakest weekday, margin and returns when the file has them, plus a weekly plan of 3–6 actions, each with the number behind it and a success metric.
> Built for how shop files actually look: Arabic or English headers, Arabic-Indic digits, dd/mm/yyyy dates, currency suffixes, a title row above the header, blank rows and total rows.
> Runs as a local MCP server: Python 3 standard library only, no upload, no API key, no telemetry.

**Description (AR):**
> وجّه الوكيل لملف مبيعاتك واسأله: أعمل إيه الأسبوع الجاي؟ الأداة تقرا الملف وترجّع الإيراد والكميات وأفضل الأصناف والأصناف الراكدة واتجاه آخر ٧ أيام وأقوى وأضعف يوم، والهامش والمرتجعات لو موجودين، ومعاها خطة أسبوعية من ٣ لـ٦ خطوات كل واحدة برقمها ومقياس نجاحها.
> مبنية على شكل ملفات المحلات الحقيقية: أعمدة عربي أو إنجليزي، أرقام عربية، تواريخ يوم/شهر/سنة، عملة ملزوقة، صف عنوان فوق الجدول، صفوف فاضية وصف إجمالي.
> تشتغل كـ MCP server محلي: بايثون ٣ بمكتبة قياسية بس، مفيش رفع، مفيش API key، مفيش تتبع.

**Keywords (brand-scoped, as the catalog review asks):** `mongez`, `mongez sales`, `تحليل مبيعات`, `sales analysis`, `sales report`, `weekly sales plan`, `retail sales excel`
**Domains:** `mongezai.online`
**Category:** `analytics`
**Homepage:** https://www.mongezai.online
**Logo URL (after push):** https://raw.githubusercontent.com/ahmedalsharqwi2-gif/mongez-sales-analyst/main/assets/logo.svg

## 3. Test steps for the reviewer

1. Clone the repo. Nothing to install: Python 3.8+ and the standard library.
2. Register the server:
   `{"mcpServers":{"mongez":{"type":"stdio","command":"python3","args":["<repo>/server/mongez_mcp.py"]}}}`
3. `python3 tests/test_client.py tests/sample_sales_ar.csv both` — speaks real MCP and prints the full report from the Arabic sample (909 rows, 18 products, 90 days).
4. In the app: ask "حلل ملف المبيعات ده وقولي خطة الأسبوع" with `tests/sample_sales_en.xlsx`, or "analyze this sales file" with `tests/sample_sales_ar.csv`.
5. Error paths: a missing path returns `FILE_NOT_FOUND`, a file with no money column returns `NO_AMOUNT_COLUMN`, an unknown tool returns JSON-RPC `-32602`.

No credentials are needed for any of this.

## 4. What publishing still needs

1. **A public GitHub repo** under Ahmed's account — `ahmedalsharqwi2-gif/mongez-sales-analyst` is the name the manifests already point at. I can't push (no GitHub access here); the local repo is committed and ready to push.
2. **Route A:** the submit form — work email, organization name + handle, repo URL, logo URL, website, listing surfaces, test steps, Publisher Terms, and the "tested locally and in the app" checkbox. That checkbox needs one real run inside Grok Build by Ahmed; I tested over MCP directly but not inside the Grok Build app.
3. **Route B:** PR to `xai-org/plugin-marketplace` with the pinned commit SHA and the regenerated index.
4. **Decisions only Ahmed can make:** the license (MIT is filled in as the default — the catalog requires a stated license), the organization handle (e.g. `@mongez`), whether to list on Grok Bot and Cursor as well as Grok, and whether the plugin stays free or points users to a paid Mongez plan.

## 5. Facts worth knowing before submitting

- Grok's own listing surface is marked **"coming soon"** on the submit form; Grok Bot and Cursor are live options today.
- Every listed plugin is open source and reviewed by hand, and each update is re-reviewed. A public repo is not optional.
- `python3` must exist on the user's machine. Windows users may need `python` — that is the one install caveat, and the README states it.
- Legacy `.xls` is rejected with a clear message; `.xlsx`, `.xlsm`, `.csv`, `.tsv` work.
