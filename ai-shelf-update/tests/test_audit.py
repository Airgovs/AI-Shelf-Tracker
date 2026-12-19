from ai_shelf.audit import analyse_html

FULL = """<html><head><title>Polo</title>
<meta name="description" content="A polo shirt">
<link rel="canonical" href="https://x.com/p">
<link rel="alternate" hreflang="en-gb" href="https://x.com/gb/p">
<link rel="alternate" hreflang="es-es" href="https://x.com/es/p">
<script type="application/ld+json">
{"@context": "https://schema.org", "@graph": [
  {"@type": "BreadcrumbList"},
  {"@type": "Product", "name": "Polo", "image": "i.jpg", "description": "d", "brand": {"@type": "Brand", "name": "X"},
   "sku": "123", "color": "Navy", "material": "Cotton",
   "aggregateRating": {"ratingValue": 4.5}, "review": [{"reviewBody": "Nice"}],
   "offers": {"@type": "Offer", "price": "95.00", "priceCurrency": "GBP", "availability": "https://schema.org/InStock"}}
]}
</script></head><body></body></html>"""

BARE = "<html><head><title>Polo</title></head><body>No structured data</body></html>"

BROKEN = '<html><head><script type="application/ld+json">{not json</script></head></html>'


def test_full_product():
    r = analyse_html(FULL)
    assert r["product_schema"] is True
    assert r["completeness"] == 100.0
    assert r["missing_fields"] == []
    assert r["hreflang_count"] == 2 and r["canonical"] and r["meta_description"]


def test_no_schema():
    r = analyse_html(BARE)
    assert r["product_schema"] is False and r["completeness"] == 0.0


def test_broken_json_is_ignored():
    assert analyse_html(BROKEN)["product_schema"] is False


def test_aggregate_offer():
    html = """<script type="application/ld+json">{"@type": "Product", "name": "P",
      "offers": {"@type": "AggregateOffer", "lowPrice": 50, "priceCurrency": "EUR",
                 "offers": [{"availability": "InStock"}]}}</script>"""
    f = analyse_html(html)["fields"]
    assert f["price"] and f["currency"] and f["availability"]
