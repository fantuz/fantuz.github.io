"""Add static, localized social and search metadata to rendered portfolio pages."""
from html import escape
from html.parser import HTMLParser
import json

ROOT_URL = "https://fantuz.github.io/"
CARD_URL = ROOT_URL + "social-card.png"
ALT = {
    "en": "Massimiliano Fantuzzi — open-source portfolio: networking, Linux, audio and SDR",
    "fr": "Massimiliano Fantuzzi — portfolio open source : réseaux, Linux, audio et SDR",
    "it": "Massimiliano Fantuzzi — portfolio open source: reti, Linux, audio e SDR",
}
LOCALE = {"en": "en_US", "fr": "fr_FR", "it": "it_IT"}


class Head(HTMLParser):
    """Read the existing translated title, description and canonical exactly once."""
    def __init__(self):
        super().__init__()
        self.title = ""
        self.description = []
        self.canonical = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "title":
            self.in_title = True
        elif tag == "meta" and attr.get("name") == "description":
            self.description.append(attr.get("content"))
        elif tag == "link" and attr.get("rel") == "canonical":
            self.canonical.append(attr.get("href"))

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data


def add_metadata(page, lang):
    head, separator, body = page.partition("</head>")
    if not separator:
        raise ValueError("Missing portfolio head")
    parser = Head()
    parser.feed(head)
    parser.close()
    expected = ROOT_URL + ("" if lang.code == "en" else lang.page)
    if not parser.title or len(parser.description) != 1 or not parser.description[0]:
        raise ValueError("Missing or duplicate title/description")
    if parser.canonical != [expected]:
        raise ValueError(f"Wrong canonical URL for {lang.code}: {parser.canonical}")
    description = parser.description[0]
    og = {
        "og:type": "website",
        "og:site_name": "Massimiliano Fantuzzi",
        "og:title": parser.title,
        "og:description": description,
        "og:url": expected,
        "og:locale": LOCALE[lang.code],
        "og:image": CARD_URL,
        "og:image:type": "image/png",
        "og:image:width": "1200",
        "og:image:height": "630",
        "og:image:alt": ALT[lang.code],
    }
    twitter = {
        "twitter:card": "summary_large_image",
        "twitter:title": parser.title,
        "twitter:description": description,
        "twitter:image": CARD_URL,
        "twitter:image:alt": ALT[lang.code],
    }
    structured = {
        "@context": "https://schema.org",
        "@type": "ProfilePage",
        "url": expected,
        "name": parser.title,
        "description": description,
        "inLanguage": lang.code,
        "image": CARD_URL,
        "mainEntity": {
            "@type": "Person",
            "name": "Massimiliano Fantuzzi",
            "url": ROOT_URL,
            "sameAs": ["https://github.com/fantuz"],
        },
    }
    tags = [f'<meta property="{key}" content="{escape(value)}">' for key, value in og.items()]
    tags.extend(f'<meta property="og:locale:alternate" content="{locale}">'
                for code, locale in LOCALE.items() if code != lang.code)
    tags.extend(f'<meta name="{key}" content="{escape(value)}">' for key, value in twitter.items())
    data = json.dumps(structured, ensure_ascii=False).replace("<", "\\u003c")
    tags.append(f'<script type="application/ld+json">{data}</script>')
    return head + "\n".join(tags) + "\n" + separator + body
