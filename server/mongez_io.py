"""Reading sales files (CSV/TSV/XLSX) with Arabic + English column detection.

Standard library only: no paid API, no external packages, no network.
"""
import csv
import io
import os
import re
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, date, timedelta

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

SYNONYMS = {
    "date": ["date", "day", "orderdate", "invoicedate", "dt", "saledate", "soldon", "sold", "datesold", "solddate", "dayofsale",
             "تاريخ", "التاريخ", "تاريخالبيع", "التاريخالميلادي", "يوم", "تاريخالفاتوره"],
    "product": ["product", "productname", "item", "itemname", "sku", "description", "itemdescription",
                "الصنف", "المنتج", "اسمالمنتج", "اسمالصنف", "البضاعه", "البيان", "الماده", "اسمالسلعه", "السلعه"],
    "qty": ["qty", "quantity", "units", "unitssold", "count", "pieces",
            "الكميه", "العدد", "عددالقطع", "الوحدات", "كميهمباعه"],
    "price": ["price", "unitprice", "sellingprice", "saleprice", "سعر", "سعرالوحده", "السعر", "سعرالبيع", "سعرالقطعه"],
    "total": ["total", "totalamount", "amount", "revenue", "sales", "salesamount", "net", "netamount",
              "grandtotal", "linetotal", "value",
              "الاجمالي", "الاجماليالكلي", "المبلغ", "القيمه", "قيمهالمبيعات", "اجماليالمبيعات",
              "صافي", "صافيالمبيعات", "الايراد", "المبيعات", "اجماليالقيمه"],
    "cost": ["cost", "unitcost", "costprice", "purchaseprice", "totalcost",
             "التكلفه", "سعرالتكلفه", "تكلفه", "التكلفهالاجماليه", "تكلفهالشراء"],
    "branch": ["branch", "store", "shop", "location", "outlet", "الفرع", "المحل", "المتجر", "الموقع", "فرع"],
    "customer": ["customer", "client", "customername", "buyer", "العميل", "اسمالعميل", "الزبون", "المشتري"],
    "payment": ["payment", "paymentmethod", "method", "طريقهالدفع", "الدفع", "طريقهالسداد", "نوعالدفع"],
    "returns": ["return", "returns", "returned", "refund", "returnamount",
                "مرتجع", "المرتجعات", "استرجاع", "مرتجعالمبيعات", "قيمهالمرتجعات"],
    "order": ["order", "orderno", "invoice", "invoiceno", "billno", "transactionid",
              "رقمالفاتوره", "رقمالطلب", "الفاتوره", "رقمالعمليه"],
}

AR_MONTHS = {
    "يناير": 1, "فبراير": 2, "مارس": 3, "ابريل": 4, "أبريل": 4, "مايو": 5, "يونيو": 6,
    "يوليو": 7, "اغسطس": 8, "أغسطس": 8, "سبتمبر": 9, "اكتوبر": 10, "أكتوبر": 10,
    "نوفمبر": 11, "ديسمبر": 12,
}
EN_MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def norm_key(s):
    """Normalise a header for synonym matching (Arabic-aware)."""
    if s is None:
        return ""
    s = str(s).strip().lower()
    s = s.replace("ـ", "").translate(AR_DIGITS)
    s = re.sub(r"[\u064b-\u0652]", "", s)  # harakat
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    s = re.sub(r"[^0-9a-z\u0600-\u06ff]+", "", s)
    for cur in ("egp", "usd", "sar", "aed", "qar", "kwd", "jod", "mad", "tnd", "dzd", "lyd", "sdg"):
        if s.endswith(cur) and len(s) > len(cur):
            s = s[: -len(cur)]
            break
    return s


def to_number(v):
    """Parse a cell into a float. Handles Arabic-Indic digits, currency, thousands, negatives."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().translate(AR_DIGITS)
    if not s:
        return None
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg, s = True, s[1:-1]
    if s.endswith("-"):
        neg, s = True, s[:-1]
    s = s.replace("\u066b", ".").replace("\u066c", ",")
    s = re.sub(r"(?i)(egp|usd|sar|aed|ج\.?م|جنيه|ريال|درهم|\$|%)", "", s)
    s = s.replace(" ", "").replace("\u00a0", "")
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
    try:
        n = float(s)
    except ValueError:
        return None
    return -n if neg else n


def to_date(v, dayfirst=True):
    """Parse a cell into a date. Handles Excel serials, ISO, d/m/Y, m/d/Y, Arabic month names."""
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip().translate(AR_DIGITS)
    if not s:
        return None
    s = s.split(" ")[0] if re.search(r"\d{1,2}:\d{2}", s) else s
    # Excel serial date
    if re.fullmatch(r"\d{5}(\.\d+)?", s):
        n = float(s)
        if 20000 < n < 60000:
            return date(1899, 12, 30) + timedelta(days=int(n))
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})", s)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000 if y < 70 else 1900
        d, mo = (a, b) if dayfirst else (b, a)
        if d > 31 or mo > 12:
            d, mo = mo, d
        try:
            return date(y, mo, d)
        except ValueError:
            return None
    low = s.lower()
    m = re.fullmatch(r"(\d{1,2})\s+([^\s]+)\s+(\d{2,4})", low)
    if m:
        day_n, mon_s, y = int(m.group(1)), m.group(2), int(m.group(3))
        if y < 100:
            y += 2000
        mo = AR_MONTHS.get(mon_s) or EN_MONTHS.get(mon_s[:3])
        if mo:
            try:
                return date(y, mo, day_n)
            except ValueError:
                return None
    return None


def _read_csv_bytes(raw):
    for enc in ("utf-8-sig", "cp1256", "utf-8", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        return []
    sample = text[:8000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        delim = dialect.delimiter
    except csv.Error:
        delim = "\t" if sample.count("\t") > sample.count(",") else ("," if "," in sample else ";")
    return [r for r in csv.reader(io.StringIO(text), delimiter=delim)]


def _xlsx_sheet_path(zf):
    try:
        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
              "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
        first = wb.find("m:sheets/m:sheet", ns)
        rid = first.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
        rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        for rel in rels:
            if rel.get("Id") == rid:
                target = rel.get("Target").lstrip("/")
                return target if target.startswith("xl/") else "xl/" + target
    except Exception:
        pass
    names = sorted(n for n in zf.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n))
    return names[0] if names else None


def _read_xlsx(path):
    rows = []
    with zipfile.ZipFile(path) as zf:
        shared = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter(
                    "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")))
        sheet = _xlsx_sheet_path(zf)
        if not sheet:
            return rows
        ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        root = ET.fromstring(zf.read(sheet))
        for row in root.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row"):
            cells = {}
            for c in row.findall("m:c", ns):
                ref = c.get("r") or ""
                col = re.match(r"([A-Z]+)", ref)
                idx = 0
                if col:
                    for ch in col.group(1):
                        idx = idx * 26 + (ord(ch) - 64)
                    idx -= 1
                t = c.get("t")
                v = c.find("m:v", ns)
                if t == "s" and v is not None:
                    val = shared[int(v.text)] if v.text and int(v.text) < len(shared) else ""
                elif t == "inlineStr":
                    is_ = c.find("m:is", ns)
                    val = "".join(x.text or "" for x in is_.iter(
                        "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")) if is_ is not None else ""
                else:
                    val = v.text if v is not None else ""
                cells[idx] = val
            if cells:
                width = max(cells) + 1
                rows.append([cells.get(i, "") for i in range(width)])
    return rows


def read_table(path):
    """Return (rows, note). rows is a list of lists of raw cell values."""
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        return _read_xlsx(path), "xlsx"
    if ext == ".xls":
        raise ValueError("UNSUPPORTED_XLS")
    with open(path, "rb") as f:
        raw = f.read()
    return _read_csv_bytes(raw), "csv"


def detect_header(rows):
    """Find the header row: the row in the first 10 that matches the most known columns."""
    best, best_hits = 0, 0
    keys = {syn for syns in SYNONYMS.values() for syn in syns}
    for i, row in enumerate(rows[:10]):
        hits = sum(1 for c in row if norm_key(c) in keys)
        if hits > best_hits:
            best, best_hits = i, hits
    if best_hits < 2:
        return 0, {}
    return best, map_columns(rows[best])


FIELD_ORDER = ["date", "product", "qty", "cost", "price", "total", "returns",
               "branch", "customer", "payment", "order"]


def map_columns(header_row):
    """Exact match first, then a looser substring pass (e.g. "Amount (EGP)", "Sold On")."""
    mapping = {}
    taken = set()
    for idx, cell in enumerate(header_row):
        k = norm_key(cell)
        if not k or k in taken:
            continue
        for field in FIELD_ORDER:
            if field in mapping:
                continue
            if k in SYNONYMS[field]:
                mapping[field] = idx
                taken.add(k)
                break
    for idx, cell in enumerate(header_row):
        if idx in mapping.values():
            continue
        k = norm_key(cell)
        if len(k) < 4:
            continue
        for field in FIELD_ORDER:
            if field in mapping:
                continue
            if any(len(syn) >= 4 and (syn in k or k in syn) for syn in SYNONYMS[field]):
                mapping[field] = idx
                break
    return mapping


def sniff_dayfirst(values):
    """Decide d/m vs m/d by scanning for an unambiguous value."""
    for v in values:
        s = str(v).translate(AR_DIGITS)
        m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})", s.split(" ")[0])
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a > 12 and b <= 12:
                return True
            if b > 12 and a <= 12:
                return False
    return True
