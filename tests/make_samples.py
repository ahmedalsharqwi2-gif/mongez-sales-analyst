"""Generate two realistic test files: an Arabic CSV export and an English XLSX export."""
import csv
import random
from datetime import date, timedelta

random.seed(20261226)

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

PRODUCTS = [
    # name_ar, name_en, price, weight
    ("لبن جهينة ١ لتر", "Juhayna Milk 1L", 38, 22),
    ("جبنة رومي كيلو", "Roumy Cheese 1kg", 320, 9),
    ("بيض ٣٠ بيضة", "Eggs 30 pcs", 165, 12),
    ("عيش فينو", "Fino Bread", 12, 26),
    ("زيت عافية ٢ لتر", "Afia Oil 2L", 210, 7),
    ("سكر كيلو", "Sugar 1kg", 45, 11),
    ("أرز مصري كيلو", "Egyptian Rice 1kg", 55, 10),
    ("شاي العروسة ٢٥٠ جم", "El Arosa Tea 250g", 95, 8),
    ("نسكافيه ١٠٠ جم", "Nescafe 100g", 180, 5),
    ("شيبسي عائلي", "Family Chips", 25, 15),
    ("مياه معدنية ١.٥ لتر", "Mineral Water 1.5L", 8, 24),
    ("عصير جهينة ١ لتر", "Juhayna Juice 1L", 32, 9),
    ("مناديل ٥ علب", "Tissues 5 packs", 70, 6),
    ("مسحوق غسيل ٣ كيلو", "Washing Powder 3kg", 240, 4),
    ("شامبو هيد آند شولدرز", "Head & Shoulders Shampoo", 195, 3),
    ("بسكويت شاي", "Tea Biscuits", 15, 13),
    ("لانشون حلواني كيلو", "Luncheon 1kg", 260, 4),
    ("فول مدمس معلب", "Canned Fava Beans", 20, 14),
]

BRANCHES = ["الفرع الرئيسي", "فرع طنطا الجديد"]
PAYMENTS = ["كاش", "فودافون كاش", "انستاباي"]
CUSTOMERS = ["عميل نقدي", "مطعم النور", "كافيه الصفا", "سوبر ماركت الأمانة", "بيت الطلبة"]


def daily_rows(days=90, end=date(2026, 12, 24)):
    """Yield (day, product_index, qty, total) with weekday effects, a dip and a spike."""
    start = end - timedelta(days=days - 1)
    for i in range(days):
        d = start + timedelta(days=i)
        # weekly seasonality: Thursday/Saturday strong, Friday weak (Egyptian retail)
        factor = {3: 1.25, 4: 0.7, 5: 1.3, 0: 1.0, 1: 0.95, 2: 1.0, 6: 1.05}[d.weekday()]
        # gradual growth, a bad week in the middle, and a big spike near the end
        trend = 1.0 + (i / days) * 0.18
        if 40 <= i <= 46:
            trend *= 0.62          # a weak week (stock issues / weather)
        if d == end - timedelta(days=5):
            trend *= 1.9           # one-off spike day
        for pi, (_, _, price, weight) in enumerate(PRODUCTS):
            p = (weight / 100.0) * 5.0 * factor * trend
            if random.random() > min(0.95, p):
                continue
            qty = max(1, int(round(random.gauss(2.2, 1.1))))
            if pi in (0, 3, 10, 15):   # fast movers sell in volume
                qty = max(1, int(round(random.gauss(7, 3))))
            total = round(qty * price * random.uniform(0.97, 1.03), 2)
            yield d, pi, qty, total


def write_arabic_csv(path):
    """Arabic headers, Arabic-Indic digits, dd/mm/yyyy, currency suffix, one total row, a few blanks."""
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["التاريخ", "اسم الصنف", "الكمية", "سعر الوحدة", "الإجمالي", "الفرع", "طريقة الدفع"])
        for n, (d, pi, qty, total) in enumerate(daily_rows()):
            if n % 97 == 0:
                continue                      # a few missing rows, like a real export
            name = PRODUCTS[pi][0]
            price = PRODUCTS[pi][2]
            row = [d.strftime("%d/%m/%Y"), name, str(qty), str(price), "%s ج.م" % total,
                   random.choice(BRANCHES), random.choice(PAYMENTS)]
            if n % 211 == 0:
                row[2] = ""                   # blank quantity
            w.writerow([str(c).translate(AR_DIGITS) if i < 5 else c for i, c in enumerate(row)])
        w.writerow(["", "الإجمالي", "", "", "", "", ""])


def write_english_xlsx(path):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Sales"
    ws.append(["Date", "Product", "Qty", "Unit Price", "Total", "Cost", "Branch", "Customer", "Payment"])
    for d, pi, qty, total in daily_rows(days=90):
        name = PRODUCTS[pi][1]
        price = PRODUCTS[pi][2]
        cost = round(total * random.uniform(0.66, 0.78), 2)
        ws.append([d, name, qty, price, total, cost,
                   random.choice(["Main Branch", "New Branch"]),
                   random.choice(CUSTOMERS), random.choice(["Cash", "Instapay", "Vodafone Cash"])])
    for row in ws.iter_rows(min_row=2, min_col=1, max_col=1):
        for cell in row:
            cell.number_format = "yyyy-mm-dd"
    wb.save(path)


if __name__ == "__main__":
    write_arabic_csv("tests/sample_sales_ar.csv")
    write_english_xlsx("tests/sample_sales_en.xlsx")
    print("written")
