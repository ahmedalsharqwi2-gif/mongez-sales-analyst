"""Markdown report renderer for the Mongez sales analysis (Arabic / English / both)."""
from datetime import date


def _fmt(n, currency=""):
    if n is None:
        return "-"
    if isinstance(n, float):
        n = round(n, 2)
        return "{:,.2f}".format(n)
    return ("%s%s" % (("{:,}".format(n)), (" " + currency) if currency else "")).strip()


def _d(iso, language):
    """Date in the reader's usual format: dd/mm/yyyy for Arabic, yyyy-mm-dd for English."""
    if not iso:
        return "-"
    y, m, d = iso.split("-")
    return "%s/%s/%s" % (d, m, y) if language == "ar" else iso


def _dims(add, r, language):
    """Extra breakdowns that only exist when the file carries them."""
    o = r.get("optional") or {}
    anom = r.get("anomalies") or []
    rows = []
    if o.get("margin_pct") is not None:
        rows.append(("الهامش والربح", "Margin",
                     "%s%% هامش، ربح %s" % (o["margin_pct"], _fmt(o.get("gross_profit"))),
                     "%s%% margin, %s gross profit" % (o["margin_pct"], _fmt(o.get("gross_profit")))))
    if o.get("returns_pct") is not None:
        rows.append(("المرتجعات", "Returns", "%s%% من الإيراد" % o["returns_pct"],
                     "%s%% of revenue" % o["returns_pct"]))
    if o.get("branches"):
        rows.append(("الفروع", "Branches",
                     "، ".join("%s %s%%" % (b["name"], b["share_pct"]) for b in o["branches"][:3]),
                     ", ".join("%s %s%%" % (b["name"], b["share_pct"]) for b in o["branches"][:3])))
    if o.get("payments"):
        rows.append(("طرق الدفع", "Payment methods",
                     "، ".join("%s %s%%" % (b["name"], b["share_pct"]) for b in o["payments"][:3]),
                     ", ".join("%s %s%%" % (b["name"], b["share_pct"]) for b in o["payments"][:3])))
    c = o.get("customers")
    if c and c.get("top"):
        tail_ar = ("، %s عميل، أكبر ٥ = %s%%" % (c["count"], c["top5_share_pct"])) if c.get("top5_share_pct") else ""
        tail_en = (", %s customers, top 5 = %s%%" % (c["count"], c["top5_share_pct"])) if c.get("top5_share_pct") else ""
        rows.append(("أكبر العملاء", "Top customers",
                     "، ".join("%s (%s)" % (x["name"], _fmt(x["revenue"])) for x in c["top"][:3]) + tail_ar,
                     ", ".join("%s (%s)" % (x["name"], _fmt(x["revenue"])) for x in c["top"][:3]) + tail_en))
    if anom:
        rows.append(("أيام غير عادية", "Unusual days",
                     "، ".join("%s %s (%s)" % (_d(a["date"], "ar"), _fmt(a["revenue"]),
                                               "قفزة" if a["kind"] == "spike" else "هبوط") for a in anom[:3]),
                     ", ".join("%s %s (%s)" % (a["date"], _fmt(a["revenue"]), a["kind"]) for a in anom[:3])))
    if not rows:
        return
    add("## %s" % ("أبعاد إضافية" if language == "ar" else "Extra breakdowns"))
    add("")
    add("| %s | %s |" % (("البند", "القيمة") if language == "ar" else ("Item", "Value")))
    add("|---|---|")
    for ar_label, en_label, ar_val, en_val in rows:
        add("| %s | %s |" % ((ar_label, ar_val) if language == "ar" else (en_label, en_val)))
    add("")


def _label(language):
    return {
        "ar": {
            "title": "تقرير تحليل المبيعات",
            "file": "الملف والفترة",
            "key": "الأرقام الأساسية",
            "trend": "الاتجاه",
            "top": "أفضل الأصناف",
            "slow": "أصناف راكدة",
            "quality": "جودة البيانات",
            "plan": "خطة الأسبوع",
            "product": "الصنف",
            "revenue": "الإيراد",
            "qty": "الكمية",
            "share": "النسبة",
            "rows": "صفوف",
            "from": "من",
            "to": "إلى",
            "days": "يوم",
        },
        "en": {
            "title": "Sales Analysis Report",
            "file": "File and period",
            "key": "Key numbers",
            "trend": "Trend",
            "top": "Top products",
            "slow": "Slow movers",
            "quality": "Data quality",
            "plan": "Weekly plan",
            "product": "Product",
            "revenue": "Revenue",
            "qty": "Qty",
            "share": "Share",
            "rows": "rows",
            "from": "from",
            "to": "to",
            "days": "days",
        },
    }[language]


def render_report(r, language="both"):
    out = []
    t = r["totals"]
    period = r.get("period", {})
    trend = r.get("trend", {})
    products = r.get("products", {})
    optional = r.get("optional", {})

    def add(s=""):
        out.append(s)

    if language in ("ar", "both"):
        L = _label("ar")
        add("# %s | منجز" % L["title"])
        add("")
        if period:
            add("**%s:** %s → %s" % (L["file"], _d(period.get("start"), "ar"), _d(period.get("end"), "ar")))
        add("")
        add("| %s | %s |" % (L["key"], ""))
        add("|---|---|")
        add("| الإيراد الكلي | %s |" % _fmt(t["revenue"]))
        add("| الكمية المباعة | %s |" % _fmt(t["quantity"]))
        add("| عدد صفوف البيع | %s |" % _fmt(t["line_items"]))
        add("| عدد الأصناف | %s |" % _fmt(t["products"]))
        if t.get("avg_daily_revenue") is not None:
            add("| متوسط الإيراد اليومي | %s |" % _fmt(t["avg_daily_revenue"]))
        if optional.get("gross_profit") is not None:
            add("| الربح الإجمالي | %s (هامش %s%%) |" % (_fmt(optional["gross_profit"]), optional.get("margin_pct")))
        if optional.get("returns_pct") is not None:
            add("| المرتجعات | %s%% |" % optional["returns_pct"])
        add("")
        if trend:
            ch = trend.get("change_pct")
            add("## %s" % L["trend"])
            add("")
            add("- آخر ٧ أيام: %s مقابل %s للـ٧ اللي قبلهم%s" % (
                _fmt(trend.get("last7_revenue")), _fmt(trend.get("prev7_revenue")),
                ("، تغير **%s%%**" % ch) if ch is not None else ""))
            bd, wd = trend.get("best_day"), trend.get("worst_day")
            if bd and wd:
                add("- أعلى يوم: %s (%s) / أضعف يوم: %s (%s)" % (
                    _d(bd["date"], "ar"), _fmt(bd["revenue"]), _d(wd["date"], "ar"), _fmt(wd["revenue"])))
            bw, ww = trend.get("best_weekday"), trend.get("worst_weekday")
            if bw and ww:
                add("- أفضل يوم في الأسبوع: %s (%s) / أضعف يوم: %s (%s)" % (
                    bw["weekday_ar"], _fmt(bw["avg_revenue"]), ww["weekday_ar"], _fmt(ww["avg_revenue"])))
            add("")
        add("## %s" % L["top"])
        add("")
        add("| %s | %s | %s | %s |" % (L["product"], L["revenue"], L["qty"], L["share"]))
        add("|---|---|---|---|")
        for p in products.get("top_by_revenue", []):
            add("| %s | %s | %s | %s%% |" % (p["product"], _fmt(p["revenue"]), _fmt(p["quantity"]), p.get("revenue_share_pct", "-")))
        add("")
        slow = products.get("slow_movers") or []
        quiet = products.get("quiet_threshold_days")
        add("## %s" % L["slow"])
        add("")
        if slow:
            for p in slow:
                add("- %s: إيراد %s، اتباع في %s يوم بس" % (p["product"], _fmt(p["revenue"]), p["active_days"]))
        elif quiet is None:
            add("- الملف صغير (أقل من ٣٠ صف بيع): مش كفاية نحكم على الأصناف الراكدة")
        else:
            add("- مفيش صنف راكد: كل الأصناف اتباعت في أكثر من %s يوم" % quiet)
            weak = products.get("weakest_items") or []
            if weak:
                add("- أقل الأصناف إيرادًا: %s" % "، ".join("%s (%s)" % (p["product"], _fmt(p["revenue"])) for p in weak))
        add("")
        _dims(add, r, "ar")
        add("## %s" % L["quality"])
        add("")
        add("- الصفوف: %s مستخدمة من %s، %s متجاهلة" % (
            r["file"]["rows_used"], r["file"]["rows_total"], r["file"]["rows_skipped"]))
        add("- الأعمدة المكتشفة: %s" % "، ".join(r["file"]["columns_detected"]))
        if r["data_quality"]["missing_fields"]:
            add("- أعمدة ناقصة: %s" % "، ".join(r["data_quality"]["missing_fields"]))
        if r["data_quality"]["issues"]:
            add("- ملاحظات: %s" % "، ".join(r["data_quality"]["issues"]))
        add("")
        add("## %s" % L["plan"])
        add("")
        for i, a in enumerate(r["weekly_plan"]["actions"], 1):
            add("%d. %s" % (i, a["ar"]))
            add("   - مقياس النجاح: %s" % a["metric_ar"])
        add("")

    if language in ("en", "both"):
        L = _label("en")
        if language == "both":
            add("---")
            add("")
        add("# %s | Mongez" % L["title"])
        add("")
        if period:
            add("**%s:** %s → %s" % (L["file"], period.get("start"), period.get("end")))
            add("")
        add("| %s | %s |" % (L["key"], "Value"))
        add("|---|---|")
        add("| Total revenue | %s |" % _fmt(t["revenue"]))
        add("| Units sold | %s |" % _fmt(t["quantity"]))
        add("| Line items | %s |" % _fmt(t["line_items"]))
        add("| Products | %s |" % _fmt(t["products"]))
        if t.get("avg_daily_revenue") is not None:
            add("| Avg daily revenue | %s |" % _fmt(t["avg_daily_revenue"]))
        if optional.get("gross_profit") is not None:
            add("| Gross profit | %s (margin %s%%) |" % (_fmt(optional["gross_profit"]), optional.get("margin_pct")))
        if optional.get("returns_pct") is not None:
            add("| Returns | %s%% |" % optional["returns_pct"])
        add("")
        if trend:
            ch = trend.get("change_pct")
            add("## %s" % L["trend"])
            add("")
            add("- Last 7 days: %s vs %s the 7 before%s" % (
                _fmt(trend.get("last7_revenue")), _fmt(trend.get("prev7_revenue")),
                ("، **%s%%**" % ch) if ch is not None else ""))
            bw, ww = trend.get("best_weekday"), trend.get("worst_weekday")
            if bw and ww:
                add("- Best weekday: %s (%s) / weakest: %s (%s)" % (
                    bw["weekday"], _fmt(bw["avg_revenue"]), ww["weekday"], _fmt(ww["avg_revenue"])))
            add("")
        add("## %s" % L["top"])
        add("")
        add("| %s | %s | %s | %s |" % (L["product"], L["revenue"], L["qty"], L["share"]))
        add("|---|---|---|---|")
        for p in products.get("top_by_revenue", []):
            add("| %s | %s | %s | %s%% |" % (p["product"], _fmt(p["revenue"]), _fmt(p["quantity"]), p.get("revenue_share_pct", "-")))
        add("")
        slow = products.get("slow_movers") or []
        quiet = products.get("quiet_threshold_days")
        add("## %s" % L["slow"])
        add("")
        if slow:
            for p in slow:
                day_word = "day" if p["active_days"] == 1 else "days"
                add("- %s: %s revenue, sold on only %s %s" % (p["product"], _fmt(p["revenue"]), p["active_days"], day_word))
        elif quiet is None:
            add("- File too small (under 30 sale rows) to judge dead stock")
        else:
            add("- No dead stock: every product sold on more than %s days" % quiet)
            weak = products.get("weakest_items") or []
            if weak:
                add("- Lowest-revenue items: %s" % ", ".join("%s (%s)" % (p["product"], _fmt(p["revenue"])) for p in weak))
        add("")
        _dims(add, r, "en")
        add("## %s" % L["quality"])
        add("")
        add("- Rows: %s used of %s, %s skipped" % (
            r["file"]["rows_used"], r["file"]["rows_total"], r["file"]["rows_skipped"]))
        add("- Columns detected: %s" % ", ".join(r["file"]["columns_detected"]))
        if r["data_quality"]["missing_fields"]:
            add("- Missing columns: %s" % ", ".join(r["data_quality"]["missing_fields"]))
        if r["data_quality"]["issues"]:
            add("- Notes: %s" % ", ".join(r["data_quality"]["issues"]))
        add("")
        add("## %s" % L["plan"])
        add("")
        for i, a in enumerate(r["weekly_plan"]["actions"], 1):
            add("%d. %s" % (i, a["en"]))
            add("   - Success metric: %s" % a["metric_en"])
        add("")

    add("_Generated locally by Mongez Sales Analyst (plugin: mongez-sales-analyst) on %s. No data left this machine._"
        % date.today().isoformat())
    return "\n".join([line for line in out if line is not None])
