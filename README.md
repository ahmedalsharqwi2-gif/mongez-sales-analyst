# Mongez Sales Analyst (منجز)

A Grok Build / Cursor / Agent Plugins plugin that turns a shop's sales file into a decision: analysis, a written report, and a weekly action plan in Arabic and English.

Ask the agent: *"حلل ملف المبيعات ده وقولي أعمل إيه الأسبوع الجاي"* or *"analyze this sales export and tell me what to do next week"*, point it at an `.xlsx` or `.csv`, and it calls one tool, `analyze_sales_file`.

Everything runs locally: the file is read on your machine, nothing is uploaded, and no API key or paid service is used.

## What it answers

- How much did I sell, over what period, per day on average
- What are my top products, and how concentrated is my revenue
- Did the last 7 days go up or down against the 7 before, and by how much
- Which weekday is strong and which one is weak
- Which items are dead stock or the weakest earners
- Margin and returns, when the file carries cost or returns columns
- Anomaly days (spikes and dips) and data-quality gaps in the file
- A weekly plan: 3 to 6 actions, each with the number behind it and a success metric

## Files it reads

`.xlsx`, `.xlsm`, `.csv`, `.tsv`. Legacy `.xls` must be saved as `.xlsx` or `.csv` first.

It copes with real exports: Arabic or English headers, Arabic-Indic digits (`٢٥/١٢/٢٠٢٦`), `dd/mm/yyyy` and `m/d/Y` dates, Excel serial dates, currency symbols and suffixes (`1,140.00 ج.م`, `$1,140`), a title block above the header row, blank rows, and total rows.

Columns are detected by name. Needed: a product column plus a money column (total/amount), or quantity with unit price. Optional and used when present: date, cost, branch, customer, payment method, returns.

## Install

**Grok Build / Cursor (plugin):** install the plugin from the marketplace, or add this repo as a local plugin. The plugin registers a stdio MCP server named `mongez`, which shows up as `plugin-mongez-sales-analyst-mongez` in approval prompts.

**Any MCP client, manually:**

```json
{
  "mcpServers": {
    "mongez": {
      "type": "stdio",
      "command": "python3",
      "args": ["/absolute/path/to/mongez-grok-plugin/server/mongez_mcp.py"]
    }
  }
}
```

**Requirements:** Python 3.8 or newer. Standard library only, nothing to `pip install`.

## The tool

`analyze_sales_file`

| Argument | Type | Notes |
|---|---|---|
| `file_path` | string | Path to the sales file. Required unless `file_base64` is used. |
| `file_base64` + `filename` | string | For clients that cannot pass a path. |
| `language` | `ar` \| `en` \| `both` | Default `both`. |
| `top_n` | integer 3–20 | Default 5. |
| `save_report_to` | string | Optional path to write the Markdown report. |

Returns the Markdown report as text, and the same analysis as `structuredContent`:

```
totals      revenue, quantity, line_items, products, avg_daily_revenue
period      start, end, days, days_with_sales
trend       last7_revenue, prev7_revenue, change_pct, best/worst day, weekday pattern
products    top_by_revenue, top_by_quantity, pareto_80_count, top1_share_pct, slow_movers
optional    gross_profit, margin_pct, returns_pct, branches, payments, customers
anomalies   days beyond 2 standard deviations
weekly_plan actions with reason and success metric, in Arabic and English
```

## Test it locally

```bash
python3 tests/make_samples.py                       # rebuild the sample files
python3 tests/test_client.py tests/sample_sales_ar.csv both
python3 tests/test_client.py tests/sample_sales_en.xlsx en
python3 tests/test_client.py tests/sample_sales_messy.csv en
```

`tests/test_client.py` speaks real MCP over stdio: `initialize`, `notifications/initialized`, `tools/list`, `ping`, `tools/call`, and the error paths.

## Network, credentials and privacy

No network calls. No credentials. No telemetry. The server reads one file the user names and writes only when `save_report_to` is set. Analysis stays on the user's machine.

## License

MIT. See `LICENSE`.
