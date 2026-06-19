# Validation Rules & Algorithms

## Severity model
| Severity | Meaning | Effect on the row |
|---|---|---|
| `error` | Value is invalid and cannot be safely auto‑fixed | **Row rejected** → `rejected_rows.csv` |
| `warning` | Suspicious but usable | Row kept, flagged in the report |
| `info` | Value was auto‑normalised | Row kept; cleaned value used in output |

A row is **valid** iff it has **zero `error`‑level issues**. Every issue is recorded as `{row, column, rule, severity, message, value}`.

## Field types & rules

| Type | What it checks | Normalisation (info) |
|---|---|---|
| `string` | min/max length, regex (`regex_severity` configurable) | trim, collapse whitespace, case (`upper`/`lower`/`title`) |
| `integer` | numeric, min/max | strips thousands separators & spreadsheet `.0` |
| `decimal` | numeric, min/max | strips currency symbols/commas, quantises to `decimals` |
| `email` | RFC‑ish pattern | lower‑cased, trimmed |
| `phone` | **country‑specific** length(s) + regex | → E.164 (`+<cc><national>`) |
| `date` / `datetime` | matches one predefined `strptime` format; optional `allow_future`, `min`/`max` | → ISO‑8601 |
| `enum` | membership in `values` (case‑insensitive) | canonical casing |
| `currency_code` | in ISO‑4217 set (`currencies.json`) | upper‑cased |
| `country_code` | in country registry (`countries.json`) | upper‑cased |
| `boolean` | yes/no/true/false/1/0 | → `true`/`false` |

Plus cross‑cutting rules from the template: `required` (missing‑value detection) and `unique`/primary‑key **duplicate detection**.

## Phone algorithm (the headline)
Country resolution order: **per‑row column** (`rules.country_field`, e.g. Orders `country`) → **field default** (`rules.default_country`) → **upload default**.

```
raw → detect leading '+'
    → digits = strip all non-digits
    → if startswith(dialing_code) and (had '+' OR stripping yields a valid national length): drop dialing code
    → if startswith(trunk_prefix '0') and stripping yields a valid national length: drop trunk
    → assert len(candidate) in country.national_lengths   else ERROR phone.length
    → assert regex match (if defined)                     else ERROR phone.format
    → emit  +<dialing_code><candidate>   (E.164)
```
The guards prevent over‑stripping valid national numbers that happen to start with the country code (e.g. an Indian `91…` number that is already 10 digits is *not* treated as `+91`).

## Date algorithm
Try each format in `rules.formats` with `strptime`; first match wins and is re‑emitted as ISO‑8601. No match → `ERROR date.format` (message lists the accepted formats). Then optional `allow_future=false` and `min`/`max` bound checks.

## Duplicate detection (streaming)
For each `unique` field, the cleaned value is checked against a per‑field `set` maintained across the whole file in one pass. First occurrence is kept; subsequent ones get `ERROR duplicate`. Memory grows with *distinct keys only* (Bloom‑filter upgrade documented for extreme scale).

## Extending the rules — no code changes
- **New country:** add an entry to [`backend/app/data/countries.json`](../backend/app/data/countries.json) with `dialing_code`, `national_lengths`, optional `national_regex`, `trunk_prefix`, `example`.
- **New currency:** add to [`currencies.json`](../backend/app/data/currencies.json).
- **New dataset / changed rule:** edit [`dataset_templates.json`](../backend/app/data/dataset_templates.json) — fields are typed and carry their own `rules` object.

## Built‑in dataset templates
| Template | Primary key | Notable rules |
|---|---|---|
| `customers` | `customer_id` | phone (default country), optional email, signup date not in future — matches the Xeno sample |
| `orders` | `order_id` | **per‑row `country` drives phone**, amount > 0, ISO‑4217 currency, payment‑mode & status enums |
| `products` | `product_id` | unique SKU (pattern), price ≥ 0, quantity ≥ 0 |
| `payments` | `payment_id` | payment‑mode & status enums, paid_at not in future |
