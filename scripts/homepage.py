"""Translate the approved profile before the renderer inserts live statistics."""
from html import escape, unescape
from html.parser import HTMLParser
import re

from languages import EN, load_messages

PROFILE = load_messages("profile")


class ProfileParser(HTMLParser):
    """Edit only complete text nodes and labels. Preserve SVG, scripts and link targets."""

    def __init__(self, source, lang):
        super().__init__()
        self.source = source
        self.lang = lang
        self.offsets = [0] + [m.end() for m in re.finditer("\n", source)]
        self.edits = []
        self.used = set()

    def source_offset(self):
        line, column = self.getpos()
        return self.offsets[line - 1] + column

    def translate(self, key):
        self.used.add(key)
        return PROFILE[key][self.lang.code]

    def handle_data(self, data):
        key = data.strip()
        if key not in PROFILE:
            return
        start = self.source_offset()
        end = self.source.index("<", start)
        translated = data.replace(key, self.translate(key), 1)
        self.edits.append((start, end, escape(translated, quote=False)))

    def handle_starttag(self, tag, attrs):
        labels = {"aria-label", "data-name"}
        if tag == "meta" and ("name", "description") in attrs:
            labels.add("content")
        if not any(name in labels and value in PROFILE for name, value in attrs):
            return
        def replace(match):
            key = unescape(match[2])
            if match[1] not in labels or key not in PROFILE:
                return match[0]
            return f'{match[1]}="{escape(self.translate(key))}"'
        raw = self.get_starttag_text()
        updated = re.sub(r'\b(aria-label|data-name|content)="([^"]*)"', replace, raw)
        start = self.source_offset()
        self.edits.append((start, start + len(raw), updated))

    def translate_page(self):
        self.feed(self.source)
        self.close()
        missing = PROFILE.keys() - self.used
        if missing:
            raise ValueError(f"Update the profile translations for changed English text: {missing}")
        parts = []
        previous = 0
        for start, end, replacement in self.edits:
            parts.extend((self.source[previous:start], replacement))
            previous = end
        parts.append(self.source[previous:])
        return "".join(parts)


def homepage(source, lang):
    if lang.code == "en":
        return source
    page = ProfileParser(source, lang).translate_page()
    page = page.replace('<html lang="en">', f'<html lang="{lang.code}">')
    page = page.replace('rel="canonical" href="https://fantuz.github.io/"',
                        f'rel="canonical" href="https://fantuz.github.io/{lang.page}"')
    page = page.replace(f'href="./{EN.cv}" class="cv" download hreflang="en"',
                        f'href="./{lang.cv}" class="cv" download hreflang="{lang.code}"')
    page = page.replace(' aria-current="page"', '')
    return page.replace(f'<a lang="{lang.code}"', f'<a lang="{lang.code}" aria-current="page"')
