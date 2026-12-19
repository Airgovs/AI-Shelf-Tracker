from ai_shelf.config import Alias, Brand
from ai_shelf.extract import describe_brand, domain_of, extract_citations, find_brand_positions

RL = Brand("Ralph Lauren", [Alias("Ralph Lauren"), Alias("Polo Ralph Lauren")], ["ralphlauren.com"], True)
LAC = Brand("Lacoste", [Alias("Lacoste")], ["lacoste.com"])
GANT = Brand("GANT", [Alias("GANT", True), Alias("Gant", True)])
BOSS = Brand("Hugo Boss", [Alias("Hugo Boss"), Alias("BOSS", True)])
BRANDS = [RL, LAC, GANT, BOSS]


def test_positions_follow_first_mention():
    text = "1. Lacoste is classic.\n2. Polo Ralph Lauren is iconic.\n3. Ralph Lauren again."
    found = find_brand_positions(text, BRANDS)
    assert [f["brand"] for f in found] == ["Lacoste", "Ralph Lauren"]
    assert found[1]["position"] == 2
    assert found[1]["count"] == 3  # "Polo Ralph Lauren" also contains "Ralph Lauren"


def test_case_sensitive_alias_avoids_false_positive():
    # "gant" is French for glove; "boss" is an ordinary word
    text = "Un gant en cuir pour mon boss."
    assert find_brand_positions(text, BRANDS) == []
    assert find_brand_positions("Try GANT or BOSS.", BRANDS)[0]["brand"] == "GANT"


def test_word_boundaries():
    assert find_brand_positions("Lacostesque styling", BRANDS) == []


def test_tone_tagging():
    pos = describe_brand("Ralph Lauren is timeless and well-made.", RL)
    assert pos["tone"] == "positive"
    neg = describe_brand("Ralph Lauren is overpriced and disappointing.", RL)
    assert neg["tone"] == "negative"
    other = describe_brand("Lacoste is overpriced. Ralph Lauren exists.", RL)
    assert other["tone"] == "neutral"  # only sentences naming the brand count


def test_not_worth_is_not_counted_as_positive():
    d = describe_brand("Some say Ralph Lauren is not worth it.", RL)
    assert d["tone"] == "negative"


def test_domains():
    assert domain_of("https://www.GQ-Magazine.co.uk/article") == "gq-magazine.co.uk"
    assert domain_of("https://vertexaisearch.cloud.google.com/grounding-api-redirect/abc", "vogue.com") == "vogue.com"
    rec = {"citations": [{"url": "https://www.esquire.com/x", "title": ""}],
           "response_text": "See https://www.esquire.com/y and https://reddit.com/r/malefashion."}
    assert extract_citations(rec) == ["esquire.com", "reddit.com"]


def test_tone_label_rules():
    from ai_shelf.extract import tone_label
    assert tone_label(0, 0) == "neutral"
    assert tone_label(4, 2) == "positive"
    assert tone_label(1, 2) == "negative"
    assert tone_label(3, 3) == "mixed"


def test_google_shopping_links():
    assert domain_of("https://www.google.com/search?ibp=oshop&prds=x&q=product") == "google shopping"
    assert domain_of("https://www.google.com/search?q=polo") == "google.com"
