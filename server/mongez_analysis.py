"""Mongez sales analysis engine: rows in, analysis + report + weekly plan out.

Standard library only. Deterministic, no network, no paid API.
"""
import statistics
from datetime import date, timedelta

from mongez_io import (detect_header, read_table, sniff_dayfirst, to_date, to_number)

WEEKDAYS_AR = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
WEEKDAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _pct(new, old):
    if not old:
        return None
    return round((new - old) / old * 100.0, 1)


def parse_records(rows, header_idx, mapping, dayfirst):
    """Turn raw rows into clean sale records plus a list of data-quality issues."""
    issues = []
    records = []
    skipped = 0
    total_rows = 0
    for row in rows[header_idx + 1:]:
        if not row or all(str(c).strip() == "" for c in row):
            continue
        total_rows += 1
        def cell(field):
            idx = mapping.get(field)
            if idx is None or idx >= len(row):
                return None
            return row[idx]
        product = cell("product")
        product = str(product).strip() if product is not None else ""
        d = to_date(cell("date"), dayfirst) if "date" in mapping else None
        qty = to_number(cell("qty")) if "qty" in mapping else None
        total = to_number(cell("total")) if "total" in mapping else None
        price = to_number(cell("price")) if "price" in mapping else None
        if total is None and qty is not None and price is not None:
            total = qty * price
        if qty is None and total is not None and price:
            qty = total / price
        if qty is None:
            qty = 1.0
        if total is None and price is not None:
            total = price * qty
        if total is None:
            skipped += 1
            continue
        if any(k in product.lower() for k in ("اجمالي", "الإجمالي", "المجموع", "total", "sum")) and not d:
            skipped += 1
            continue
        rec = {
            "date": d,
            "product": product or "(بدون اسم) / (unnamed)",
            "qty": float(qty),
            "total": float(total),
        }
        cost = to_number(cell("cost")) if "cost" in mapping else None
        if cost is not None:
            rec["cost"] = cost
        for field in ("branch", "customer", "payment"):
            if field in mapping:
                v = cell(field)
                if v not in (None, ""):
                    rec[field] = str(v).strip()
        ret = to_number(cell("returns")) if "returns" in mapping else None
        if ret:
            rec["returns"] = ret
        records.append(rec)
    if "date" not in mapping:
        issues.append("no_date_column")
    elif records and not any(r["date"] for r in records):
        issues.append("dates_unparsed")
    if skipped:
        issues.append("rows_skipped:%d" % skipped)
    if not records:
        issues.append("no_usable_rows")
    return records, {"rows_total": total_rows, "rows_used": len(records), "rows_skipped": skipped}, issues


def analyze(path, language="both", top_n=5, week_start=None):
    rows, kind = read_table(path)
    if not rows:
        raise ValueError("EMPTY_FILE")
    header_idx, mapping = detect_header(rows)
    if "total" not in mapping and not ({"qty", "price"} <= set(mapping)):
        raise ValueError("NO_AMOUNT_COLUMN")
    if "product" not in mapping:
        raise ValueError("NO_PRODUCT_COLUMN")
    date_col = mapping.get("date")
    dayfirst = sniff_dayfirst([r[date_col] for r in rows[header_idx + 1:header_idx + 60]
                               if date_col is not None and date_col < len(r)]) if date_col is not None else True
    records, counts, issues = parse_records(rows, header_idx, mapping, dayfirst)
    if not records:
        raise ValueError("NO_USABLE_ROWS")

    dated = [r for r in records if r["date"]]
    have_dates = len(dated) >= max(3, int(len(records) * 0.5))
    revenue = round(sum(r["total"] for r in records), 2)
    quantity = round(sum(r["qty"] for r in records), 2)

    result = {
        "status": "ok",
        "file": {"format": kind, "rows_total": counts["rows_total"],
                 "rows_used": counts["rows_used"], "rows_skipped": counts["rows_skipped"],
                 "columns_detected": sorted(mapping.keys())},
        "data_quality": {"issues": issues, "missing_fields": [f for f in
                          ("date", "qty", "price", "cost", "branch", "customer", "payment")
                          if f not in mapping]},
        "totals": {"revenue": revenue, "quantity": quantity,
                   "line_items": len(records),
                   "products": len({r["product"] for r in records})},
    }

    # ---- product concentration
    by_product = {}
    for r in records:
        p = by_product.setdefault(r["product"], {"revenue": 0.0, "qty": 0.0, "days": set()})
        p["revenue"] += r["total"]
        p["qty"] += r["qty"]
        if r["date"]:
            p["days"].add(r["date"])
    products = []
    for name, p in by_product.items():
        products.append({"product": name, "revenue": round(p["revenue"], 2),
                         "quantity": round(p["qty"], 2), "active_days": len(p["days"]),
                         "revenue_share_pct": round(p["revenue"] / revenue * 100, 1) if revenue else None})
    top_rev = sorted(products, key=lambda x: -x["revenue"])[:top_n]
    top_qty = sorted(products, key=lambda x: -x["quantity"])[:top_n]
    cum, pareto_n = 0.0, 0
    for p in sorted(products, key=lambda x: -x["revenue"]):
        cum += p["revenue"]
        pareto_n += 1
        if revenue and cum / revenue >= 0.8:
            break
    result["products"] = {
        "top_by_revenue": top_rev,
        "top_by_quantity": top_qty,
        "count": len(products),
        "pareto_80_count": pareto_n,
        "top1_share_pct": round(top_rev[0]["revenue"] / revenue * 100, 1) if revenue and top_rev else None,
    }

    if have_dates:
        start = min(r["date"] for r in dated)
        end = max(r["date"] for r in dated)
        days = (end - start).days + 1
        daily = {}
        for r in dated:
            daily[r["date"]] = daily.get(r["date"], 0.0) + r["total"]
        result["period"] = {"start": start.isoformat(), "end": end.isoformat(), "days": days,
                            "days_with_sales": len(daily)}
        result["totals"]["avg_daily_revenue"] = round(revenue / days, 2) if days else None

        # weekday pattern
        wd = {}
        for d, v in daily.items():
            wd.setdefault(d.weekday(), []).append(v)
        pattern = [{"weekday": WEEKDAYS_EN[k], "weekday_ar": WEEKDAYS_AR[k],
                    "avg_revenue": round(statistics.fmean(v), 2), "days": len(v)}
                   for k, v in sorted(wd.items())]
        best = max(pattern, key=lambda x: x["avg_revenue"]) if pattern else None
        worst = min(pattern, key=lambda x: x["avg_revenue"]) if pattern else None

        # 7-day trend
        last7_start = end - timedelta(days=6)
        prev7_start = end - timedelta(days=13)
        last7 = sum(v for d, v in daily.items() if last7_start <= d <= end)
        prev7 = sum(v for d, v in daily.items() if prev7_start <= d < last7_start)
        top_days = sorted(daily.items(), key=lambda x: -x[1])[:3]
        result["trend"] = {
            "last7_revenue": round(last7, 2),
            "prev7_revenue": round(prev7, 2),
            "change_pct": _pct(last7, prev7),
            "best_day": {"date": max(daily, key=daily.get).isoformat(), "revenue": round(max(daily.values()), 2)},
            "worst_day": {"date": min(daily, key=daily.get).isoformat(), "revenue": round(min(daily.values()), 2)},
            "top_days": [{"date": d.isoformat(), "revenue": round(v, 2)} for d, v in top_days],
            "weekday_pattern": pattern,
            "best_weekday": best,
            "worst_weekday": worst,
        }

        # anomalies: days deviating more than 2 standard deviations
        vals = list(daily.values())
        if len(vals) >= 7:
            mu = statistics.fmean(vals)
            sd = statistics.pstdev(vals) or 0
            anomalies = []
            for d, v in sorted(daily.items()):
                if sd and abs(v - mu) / sd >= 2:
                    anomalies.append({"date": d.isoformat(), "revenue": round(v, 2),
                                      "z": round((v - mu) / sd, 2),
                                      "kind": "spike" if v > mu else "dip"})
            anomalies.sort(key=lambda x: -abs(x["z"]))
            result["anomalies"] = anomalies[:5]
            gap_days = [d for d in (start + timedelta(days=i) for i in range(days)) if d not in daily]
            result["period"]["days_without_sales"] = len(gap_days)

        # slow movers: genuinely low activity for the length of the period
        if len(products) >= 4 and len(records) >= 30:
            quiet = max(3, int(days * 0.15))
            slow = [p for p in products if p["active_days"] <= quiet]
            result["products"]["slow_movers"] = sorted(slow, key=lambda x: x["revenue"])[:top_n]
            result["products"]["weakest_items"] = sorted(products, key=lambda x: x["revenue"])[:3]
            result["products"]["quiet_threshold_days"] = quiet

    # ---- optional dimensions
    optional = {}
    if any("cost" in r for r in records):
        profit = sum(r["total"] - r.get("cost", 0.0) for r in records)
        optional["gross_profit"] = round(profit, 2)
        optional["margin_pct"] = round(profit / revenue * 100, 1) if revenue else None
    if any("returns" in r for r in records):
        ret = sum(r.get("returns", 0.0) for r in records)
        optional["returns_value"] = round(ret, 2)
        optional["returns_pct"] = round(ret / revenue * 100, 1) if revenue else None
    for field, key in (("branch", "branches"), ("payment", "payments")):
        if any(field in r for r in records):
            agg = {}
            for r in records:
                if field in r:
                    agg[r[field]] = agg.get(r[field], 0.0) + r["total"]
            optional[key] = [{"name": k, "revenue": round(v, 2),
                              "share_pct": round(v / revenue * 100, 1) if revenue else None}
                             for k, v in sorted(agg.items(), key=lambda x: -x[1])[:5]]
    if any("customer" in r for r in records):
        agg = {}
        for r in records:
            if "customer" in r:
                agg[r["customer"]] = agg.get(r["customer"], 0.0) + r["total"]
        ranked = sorted(agg.items(), key=lambda x: -x[1])
        optional["customers"] = {"count": len(agg),
                                 "top": [{"name": k, "revenue": round(v, 2)} for k, v in ranked[:5]],
                                 "top5_share_pct": round(sum(v for _, v in ranked[:5]) / revenue * 100, 1)
                                 if revenue else None}
    result["optional"] = optional
    result["weekly_plan"] = build_plan(result)
    return result


def build_plan(r):
    """Rule-based weekly plan: each action carries a reason grounded in the numbers."""
    actions = []
    products = r.get("products", {})
    trend = r.get("trend", {})
    optional = r.get("optional", {})
    top1 = (products.get("top_by_revenue") or [None])[0]

    if top1:
        actions.append({
            "ar": "ثبّت مخزون «%s» قبل الأسبوع: %s من إيراد الفترة" % (
                top1["product"], ("%s%%" % top1["revenue_share_pct"]) if top1["revenue_share_pct"] is not None else "أعلى صنف"),
            "en": "Secure stock for \"%s\" before the week - it is %s of period revenue" % (
                top1["product"], ("%s%%" % top1["revenue_share_pct"]) if top1["revenue_share_pct"] is not None else "the top item"),
            "metric_ar": "أيام بدون رصيد للصنف = 0",
            "metric_en": "zero stockout days for that item",
        })

    ch = trend.get("change_pct")
    if ch is not None:
        if ch <= -10:
            actions.append({
                "ar": "الإيراد نزل %s%% في آخر ٧ أيام مقابل الـ٧ اللي قبلهم: ابدأ الأسبوع بعرض إنقاذ على ٣ أصناف راكدة ورسالة لعملائك الحاليين" % abs(ch),
                "en": "Revenue fell %s%% in the last 7 days vs the 7 before - open the week with a rescue offer on 3 slow items plus a message to existing customers" % abs(ch),
                "metric_ar": "إيراد ٧ أيام يرجع لفوق %s" % r.get("trend", {}).get("prev7_revenue"),
                "metric_en": "7-day revenue back above %s" % r.get("trend", {}).get("prev7_revenue"),
            })
        elif ch >= 10:
            actions.append({
                "ar": "الإيراد زاد %s%% في آخر ٧ أيام: كرر نفس اللي عملته وثبّت مخزون الأصناف اللي باعت أكتر" % ch,
                "en": "Revenue grew %s%% in the last 7 days - repeat what worked and protect stock on the items that sold" % ch,
                "metric_ar": "الحفاظ على نمو ≥ %s%% أسبوعيًا" % ch,
                "metric_en": "hold weekly growth at or above %s%%" % ch,
            })

    slow = products.get("slow_movers") or products.get("weakest_items") or []
    if slow:
        names_ar = "، ".join(p["product"] for p in slow[:3])
        kind_ar = "الراكدة" if products.get("slow_movers") else "الأقل إيرادًا"
        kind_en = "slow movers" if products.get("slow_movers") else "lowest-revenue items"
        actions.append({
            "ar": "اعمل عرض/باقة على الأصناف %s (%s): حدد لها هدف بيع أسبوعي" % (kind_ar, names_ar),
            "en": "Bundle or discount the %s (%s) and set a weekly sell-through target" % (kind_en, ", ".join(p["product"] for p in slow[:3])),
            "metric_ar": "بيع ٢٠٪ من رصيدها خلال ٧ أيام",
            "metric_en": "sell through 20% of their stock in 7 days",
        })

    worst = trend.get("worst_weekday")
    best = trend.get("best_weekday")
    if worst and best and worst["weekday"] != best["weekday"]:
        actions.append({
            "ar": "أضعف يوم %s (متوسط %s) مقابل %s (%s): حط عرض أو رسالة تذكير قبل أضعف يوم" % (
                worst["weekday_ar"], "{:,.0f}".format(worst["avg_revenue"]), best["weekday_ar"], "{:,.0f}".format(best["avg_revenue"])),
            "en": "Weakest day is %s (avg %s) vs %s (%s) - run a reminder or day-specific offer before it" % (
                worst["weekday"], "{:,.0f}".format(worst["avg_revenue"]), best["weekday"], "{:,.0f}".format(best["avg_revenue"])),
            "metric_ar": "رفع متوسط أضعف يوم ١٠٪",
            "metric_en": "lift the weakest day's average by 10%",
        })

    if products.get("count") and products.get("pareto_80_count"):
        if products["pareto_80_count"] <= max(3, products["count"] * 0.2):
            actions.append({
                "ar": "%s صنف بس بيعملوا ٨٠%% من الإيراد من إجمالي %s: ركّز المساحة والشراء عليهم" % (
                    products["pareto_80_count"], products["count"]),
                "en": "Only %s products drive 80%% of revenue out of %s - focus shelf space and purchasing on them" % (
                    products["pareto_80_count"], products["count"]),
                "metric_ar": "نسبة مبيعات الأصناف العشرة الأولى",
                "metric_en": "top-10 product revenue share",
            })

    margin = optional.get("margin_pct")
    if margin is not None and margin < 20:
        actions.append({
            "ar": "هامش الربح %s%%: راجع أسعار البيع أو تكلفة الشراء لأقل ٣ أصناف هامشًا" % margin,
            "en": "Gross margin is %s%% - review price or purchase cost on the 3 lowest-margin items" % margin,
            "metric_ar": "هامش ≥ ٢٥٪",
            "metric_en": "margin at or above 25%",
        })
    rp = optional.get("returns_pct")
    if rp is not None and rp > 5:
        actions.append({
            "ar": "المرتجعات %s%% من الإيراد: راجع سببها قبل ما تكبر" % rp,
            "en": "Returns are %s%% of revenue - find the cause before it grows" % rp,
            "metric_ar": "مرتجعات < ٣٪",
            "metric_en": "returns under 3%",
        })

    cust = optional.get("customers")
    if cust and cust.get("count", 0) > 5 and cust.get("top5_share_pct") and cust["top5_share_pct"] > 40:
        actions.append({
            "ar": "أكبر ٥ عملاء = %s%% من الإيراد: تواصل معاهم الأسبوع ده قبل ما يقللوا" % cust["top5_share_pct"],
            "en": "Top 5 customers are %s%% of revenue - reach out this week before they pull back" % cust["top5_share_pct"],
            "metric_ar": "إعادة شراء من ٣ منهم على الأقل",
            "metric_en": "repeat purchase from at least 3 of them",
        })

    if r["data_quality"]["issues"]:
        actions.append({
            "ar": "نظّف البيانات: %s: أي تحليل جاي أدق لما الملف يكون كامل" % ", ".join(r["data_quality"]["issues"]),
            "en": "Clean the data: %s - every later analysis gets sharper when the file is complete" % ", ".join(r["data_quality"]["issues"]),
            "metric_ar": "ملف الأسبوع الجاي بدون صفوف ناقصة",
            "metric_en": "next week's file has no skipped rows",
        })

    return {"actions": actions[:6], "count": len(actions[:6])}
