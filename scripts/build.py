#!/usr/bin/env python3
"""Build the HARD'N'HEAVY open catalog from a Google Merchant Center TSV feed.

Usage:
    python3 scripts/build.py path/to/feed.tsv

Writes:
    data/<section>.csv, data/<section>.json - clean product data, one file per section
    catalog/<section>/<category>.md         - human-readable pages
    catalog/README.md                       - index of all categories
    README.md                               - repository front page (stats block)
"""
import csv
import json
import re
import sys
from collections import defaultdict, Counter
from datetime import date
from pathlib import Path

SITE = "https://hardnheavy.style"
UTM = "utm_source=github&utm_medium=referral&utm_campaign=open_catalog"
ROOT = Path(__file__).resolve().parent.parent

# Leave out adult items, service items and anything not meant for a public catalog.
EXCLUDE_TOP_CATEGORIES = {"Mature", "Gift Cards", "Product Add-Ons", "Uncategorized"}
EXCLUDE_TYPES = {"Intimates", "Shipping Protection", "Gift Card"}

# Map product_type -> section folder. Unknown types fall back by Google category.
SECTIONS = {
    "Footwear": ["Boots", "Shoes", "Sandals", "Sneakers", "Heels", "Creepers", "Loafers",
                  "Slippers", "Flats", "Pumps", "Mules", "Clogs", "Oxfords", "Derby"],
    "Corsets": ["Corset"],
    "Dresses": ["Dress"],
    "Tops": ["Camisole", "Bolero", "Shirt", "Blouse", "Top", "Tee", "Sweatshirt", "Hoodie", "Sweater", "Bodysuit",
              "Cardigan", "Tunic", "Turtleneck"],
    "Bottoms": ["Pants", "Trousers", "Skirt", "Shorts", "Leggings", "Jeans", "Overalls",
                "Jumpsuit", "Romper", "Capri", "Jogger", "Kilt"],
    "Outerwear": ["Coat", "Jacket", "Cape", "Cloak", "Waistcoat", "Vest", "Blazer", "Poncho",
                   "Kimono", "Shrug"],
    "Jewelry": ["Ring", "Bracelet", "Pendant", "Necklace", "Earring", "Choker", "Brooch",
                 "Piercing", "Watch", "Anklet", "Jewel"],
    "Accessories": ["Glove", "Belt", "Harness", "Neckwear", "Hat", "Bag", "Handbag", "Backpack", "Wallet",
                     "Sunglasses", "Mask", "Socks", "Tights", "Stockings", "Hair", "Scarf",
                     "Garter", "Suspender", "Cap", "Headwear", "Leg Warmer", "Scarf", "Scarves",
                     "Fedora", "Bandana", "Balaclava", "Head Accessor", "Helmet", "Lighter",
                     "Walking Stick", "Other Accessor", "Umbrella", "Fan", "Keychain"],
    "Home": ["Home", "Cup", "Mug", "Candle", "Bedding", "Rug", "Pillow", "Decor", "Sticker",
              "Blanket", "Curtain", "Lamp", "Clock", "Wall", "Kitchen", "Towel"],
    "Costumes": ["Costume", "Cosplay"],
    "Swimwear": ["Swim"],
}

NOISE_PATTERNS = [
    r"IMPORTANT.*$", r"Knowing your body measurements.*$", r"Once you know your body.*$",
    r"Size Chart.*$", r"How to Measure.*$", r"Click here.*$", r"\*These charts.*$",
    r"Note, real colors.*$", r"Please note.*$", r"Size\s*:.*$",
]


def section_for(ptype, gcat):
    low = ptype.lower()
    if re.search(r"\bhats?\b", low):
        return "Accessories"
    for section, keys in SECTIONS.items():
        for k in keys:
            if re.search(r"\b" + re.escape(k.lower()), low) and not (k == "Cap" and "capri" in low):
                return section
    top = gcat.split(" > ")
    if top and top[0] == "Home & Garden":
        return "Home"
    if len(top) > 1 and "Shoes" in top[1]:
        return "Footwear"
    if len(top) > 1 and "Jewelry" in top[1]:
        return "Jewelry"
    return "Other"


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "other"


def clean_description(raw, limit=280):
    text = raw.replace("\r", "\n")
    text = re.sub(r"<[^>]+>", " ", text)
    for pat in NOISE_PATTERNS:
        text = re.sub(pat, "", text, flags=re.S | re.I)
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    # Drop "Key: value" spec lines from the prose; they are captured as attributes.
    prose = [ln for ln in lines if not re.match(r"^[A-Za-z ]{2,30}:\s*\S", ln)]
    text = " ".join(prose)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        cut = text[:limit]
        end = max(cut.rfind(". "), cut.rfind("! "))
        text = cut[: end + 1] if end > 80 else cut.rsplit(" ", 1)[0] + "…"
    return text


def spec_lines(raw):
    specs = {}
    for ln in raw.replace("\r", "\n").split("\n"):
        m = re.match(r"^\s*([A-Za-z][A-Za-z ]{1,28}):\s*(.+?)\s*$", ln)
        if m:
            key, val = m.group(1).strip(), m.group(2).strip()
            if (key.lower() not in {"size", "note", "important"} and "notice" not in key.lower()
                    and len(val) < 80):
                specs.setdefault(key, val)
    return specs


def short_title(title):
    # Feed titles look like "Name / keyword / keyword". Keep the first part as name.
    parts = [p.strip() for p in title.split(" / ") if p.strip()]
    return parts[0] if parts else title.strip(), parts[1:]


def money(value):
    if not value:
        return None
    m = re.match(r"([\d.]+)\s*([A-Z]{3})?", value)
    return (float(m.group(1)), m.group(2) or "USD") if m else None


def shorten(text, n):
    if len(text) <= n:
        return text
    cut = text[:n]
    end = cut.rfind(". ")
    return cut[: end + 1] if end > 60 else cut.rsplit(" ", 1)[0] + "…"


def md_escape(text):
    return text.replace("|", "\\|").replace("\n", " ")


def main(feed_path):
    csv.field_size_limit(10**9)
    with open(feed_path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))

    groups = defaultdict(list)
    for r in rows:
        groups[r.get("item_group_id") or r["id"]].append(r)

    products = []
    for gid, variants in groups.items():
        r = variants[0]
        gcat = r.get("product_category") or r.get("google_product_category") or ""
        ptype = (r.get("product_type") or "").strip() or "Other"
        if gcat.split(" > ")[0] in EXCLUDE_TOP_CATEGORIES or ptype in EXCLUDE_TYPES:
            continue
        if (r.get("adult") or "").lower() in {"yes", "true"}:
            continue
        if not any(v.get("availability") == "in stock" for v in variants):
            continue
        name, keywords = short_title(r["title"])
        price = money(r.get("price"))
        sale = money(r.get("sale_price"))
        url = r.get("canonical_link") or r["link"].split("?")[0]
        products.append({
            "id": gid,
            "name": name,
            "full_title": r["title"].strip(),
            "keywords": keywords,
            "section": section_for(ptype, gcat),
            "category": ptype,
            "google_category": gcat,
            "brand": r.get("brand") or "HARD'N'HEAVY",
            "price": price[0] if price else None,
            "sale_price": sale[0] if sale else None,
            "currency": (price or ("", "USD"))[1],
            "color": r.get("color") or None,
            "material": r.get("material") or None,
            "gender": r.get("gender") or None,
            "sizes": sorted({v["size"] for v in variants if v.get("size")}),
            "attributes": spec_lines(r.get("description", "")),
            "description": clean_description(r.get("description", "")),
            "url": url,
            "image": r.get("image_link") or None,
        })

    products.sort(key=lambda p: (p["section"], p["category"], p["name"].lower()))
    today = date.today().isoformat()

    # ---- data files: one CSV and one JSON per section keeps every file small
    data_dir = ROOT / "data"
    if data_dir.exists():
        for f in data_dir.glob("*"):
            f.unlink()
    data_dir.mkdir(parents=True, exist_ok=True)
    cols = ["id", "name", "section", "category", "brand", "price", "sale_price", "currency",
            "color", "material", "gender", "sizes", "description", "url", "image"]
    by_section = defaultdict(list)
    for p in products:
        by_section[p["section"]].append(p)
    data_index = ["# Data files", "",
                  f"{len(products)} products, updated {today}. One CSV and one JSON file per section.", "",
                  "| Section | Products | CSV | JSON |", "|---|---|---|---|"]
    for section, items in sorted(by_section.items()):
        name = slug(section)
        with open(data_dir / f"{name}.json", "w", encoding="utf-8") as fh:
            json.dump({"store": "HARD'N'HEAVY", "website": SITE, "updated": today,
                       "section": section, "count": len(items), "products": items},
                      fh, ensure_ascii=False, separators=(",", ":"))
        with open(data_dir / f"{name}.csv", "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for p in items:
                w.writerow({**p, "sizes": ", ".join(p["sizes"])})
        data_index.append(f"| {section} | {len(items)} | [{name}.csv]({name}.csv) | [{name}.json]({name}.json) |")
    data_index += ["", "Fields are described in the [main README](../README.md#data-fields).", ""]
    (data_dir / "README.md").write_text("\n".join(data_index), encoding="utf-8")

    # ---- markdown pages
    cat_root = ROOT / "catalog"
    if cat_root.exists():
        for f in cat_root.rglob("*.md"):
            f.unlink()
    by_cat = defaultdict(list)
    for p in products:
        by_cat[(p["section"], p["category"])].append(p)

    index = defaultdict(list)
    for (section, category), items in sorted(by_cat.items()):
        folder = cat_root / slug(section)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{slug(category)}.md"
        prices = [p["sale_price"] or p["price"] for p in items if p["price"]]
        colors = Counter(p["color"] for p in items if p["color"]).most_common(6)
        materials = Counter(m.strip().title() for p in items if p["material"]
                            for m in re.split(r"[,/]", p["material"]) if m.strip()).most_common(6)
        cat_url = f"{SITE}/search?q={category.replace(' ', '+')}&{UTM}"
        out = [
            f"# {category} — gothic & alternative {category.lower()} by HARD'N'HEAVY",
            "",
            f"{len(items)} {category.lower()} from [HARD'N'HEAVY]({SITE}/?{UTM}), an online store "
            f"for gothic, punk, rock, steampunk and other alternative fashion with worldwide shipping.",
            "",
        ]
        if prices:
            out.append(f"- **Price range:** {min(prices):.2f}–{max(prices):.2f} USD")
        if colors:
            out.append("- **Popular colors:** " + ", ".join(c for c, _ in colors))
        if materials:
            out.append("- **Materials:** " + ", ".join(m for m, _ in materials))
        out += [f"- **Shop all:** [{category} at hardnheavy.style]({cat_url})", "",
                f"_Prices and stock as of {today}. Current prices are on the product page._", "",
                "| Product | Price | Color | Material | Description |",
                "|---|---|---|---|---|"]
        for p in items:
            price = f"{p['price']:.2f}" if p["price"] else ""
            if p["sale_price"]:
                price = f"~~{p['price']:.2f}~~ {p['sale_price']:.2f}"
            out.append("| [{}]({}?{}) | {} | {} | {} | {} |".format(
                md_escape(p["name"]), p["url"], UTM, price, md_escape(p["color"] or ""),
                md_escape(p["material"] or ""), md_escape(shorten(p["description"], 160))))
        out += ["", f"[← All categories](../README.md)", ""]
        path.write_text("\n".join(out), encoding="utf-8")
        index[section].append((category, len(items), f"{slug(section)}/{slug(category)}.md"))

    lines = ["# HARD'N'HEAVY catalog — all categories", "",
             f"{len(products)} products in {len(by_cat)} categories. Updated {today}.", ""]
    for section in sorted(index):
        lines += [f"## {section}", ""]
        for category, n, rel in sorted(index[section], key=lambda x: -x[1]):
            lines.append(f"- [{category}]({rel}) — {n}")
        lines.append("")
    (cat_root / "README.md").write_text("\n".join(lines), encoding="utf-8")

    # ---- stats block in the main README
    readme = ROOT / "README.md"
    if readme.exists():
        sec_counts = Counter(p["section"] for p in products)
        block = [f"**{len(products)} products · {len(by_cat)} categories · updated {today}**", "",
                 "| Section | Products |", "|---|---|"]
        for s, n in sec_counts.most_common():
            block.append(f"| [{s}](catalog/README.md#{slug(s)}) | {n} |")
        text = readme.read_text(encoding="utf-8")
        text = re.sub(r"<!-- STATS:START -->.*<!-- STATS:END -->",
                      "<!-- STATS:START -->\n" + "\n".join(block) + "\n<!-- STATS:END -->",
                      text, flags=re.S)
        readme.write_text(text, encoding="utf-8")

    print(f"{len(products)} products, {len(by_cat)} categories written")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
