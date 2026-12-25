---
name: mongez-sales-analysis
description: Analyze a shop's sales file (Excel or CSV) and turn it into a written report and a weekly action plan in Arabic and English. Use when someone shares a sales export, asks how their sales are doing, what sells best, why revenue moved, or what to do next week.
---

# Mongez sales analysis

Mongez (منجز) reads a shop's own sales file and answers one question: what should the owner do next week.

## When to use it

- The user shares or points at a sales file: `.xlsx`, `.xlsm`, `.csv` or `.tsv` export from a POS, Excel sheet or Google Sheets download.
- The user asks for a sales analysis, a sales report, a weekly plan, best sellers, dead stock, or why revenue went down (تحليل مبيعات، تقرير، خطة أسبوعية، أفضل الأصناف، أصناف راكدة).
- The user wants a repeatable read of the same file each week.

## How to call it

One tool: `analyze_sales_file`.

| Argument | Use |
|---|---|
| `file_path` | Path to the file. Absolute is safest. |
| `file_base64` + `filename` | Only when the file is not on disk (pasted bytes). |
| `language` | `ar`, `en` or `both` (default `both`). Match the language the user writes in. |
| `top_n` | How many products to list, 3–20, default 5. |
| `save_report_to` | Optional path to also write the Markdown report to disk. |

The file needs a money column (total/amount) or quantity plus unit price, and a product column. Date, cost, branch, customer, payment method and returns are optional and each adds a section when present. Arabic and English headers both work, as do Arabic-Indic digits, `dd/mm/yyyy` dates and currency suffixes such as `ج.م`.

## What comes back

`structuredContent` holds the numbers (`totals`, `trend`, `products`, `optional`, `anomalies`, `data_quality`, `weekly_plan`). The first text block is the same thing as a Markdown report.

## How to present it

1. Show the report to the user, or the part they asked about. Keep the numbers exactly as returned.
2. Lead with the one or two numbers that answer their question, then the weekly plan.
3. Offer the next step: rerun next week with the new export, compare two branches, or turn the plan into tasks.

## Guardrails

- Every figure must come from the tool output. Never estimate or fill a number yourself.
- If the tool returns `isError`, read the message: the file usually lacks a money or product column, or the path is wrong. Ask for the right file instead of guessing.
- The analysis runs on the user's machine. Nothing is uploaded and no key is needed. Say so if the user asks about their data.
- If rows were skipped or columns were missing, tell the user plainly; the report's data-quality section lists them.
- The plan is advice from the file, not a promise. Say what the numbers support and what needs the owner's judgement.
