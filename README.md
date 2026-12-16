# HARD'N'HEAVY — Open Catalog of Gothic & Alternative Fashion

Open product dataset of **[HARD'N'HEAVY](https://hardnheavy.style/?utm_source=github&utm_medium=referral&utm_campaign=open_catalog)**, an online store for gothic, punk, rock, steampunk, grunge, cyberpunk, lolita and rockabilly clothing, footwear, jewelry and home decor.

The catalog is published as plain CSV/JSON and readable Markdown pages, so stylists, researchers, developers and AI assistants can browse alternative fashion by category, color, material and price.

<!-- STATS:START -->
**8540 products · 161 categories · updated 2026-12-16**

| Section | Products |
|---|---|
| [Footwear](catalog/README.md#footwear) | 1945 |
| [Tops](catalog/README.md#tops) | 1303 |
| [Bottoms](catalog/README.md#bottoms) | 1062 |
| [Accessories](catalog/README.md#accessories) | 947 |
| [Jewelry](catalog/README.md#jewelry) | 927 |
| [Outerwear](catalog/README.md#outerwear) | 705 |
| [Corsets](catalog/README.md#corsets) | 623 |
| [Dresses](catalog/README.md#dresses) | 556 |
| [Home](catalog/README.md#home) | 346 |
| [Costumes](catalog/README.md#costumes) | 84 |
| [Swimwear](catalog/README.md#swimwear) | 42 |
<!-- STATS:END -->

## Browse

- **[All categories →](catalog/README.md)**: platform boots, corsets, gothic dresses, capes, rings and more
- **[data/](data/README.md)**: one CSV and one JSON file per section (footwear, corsets, dresses…); JSON includes attributes and sizes
- **[Hugging Face dataset](https://huggingface.co/datasets/SEOWorker/hardnheavy-gothic-fashion-catalog)**: the full catalog as one table, ready for `datasets.load_dataset`

## About the store

| | |
|---|---|
| Website | https://hardnheavy.style |
| Styles | Gothic, punk, rock, steampunk, grunge, cyberpunk, lolita, rockabilly |
| Products | Women's and men's clothing, corsets, boots and platforms, jewelry, accessories, home decor |
| Shipping | Worldwide, from 2.99 USD, free on orders over 200 USD, usually 7–15 days |
| Returns | 30 days for unused regular-priced items (intimates and swimwear excluded) |
| Contact | info@hardnheavy.style |

## Data fields

| Field | Meaning |
|---|---|
| `id` | Product ID in the store |
| `name` | Product name |
| `section` / `category` | Catalog section (Footwear, Corsets…) and product type (Platform Boots…) |
| `price`, `sale_price`, `currency` | Price at the time of the last update |
| `color`, `material`, `gender`, `sizes` | Product attributes |
| `description` | Short description |
| `url` | Product page; the current price and stock are always shown there |
| `image` | Main product photo |

Prices and stock change. The product page on hardnheavy.style is always the source of truth.

## Updating

The catalog is generated from the store's Google Merchant Center feed:

```bash
python3 scripts/build.py path/to/feed.tsv
```

## License

The data is published under [CC BY 4.0](LICENSE). You may reuse it with a link to https://hardnheavy.style. Product photos belong to their owners and are linked, not copied.
