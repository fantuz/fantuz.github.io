"""Static site languages and presentation formats. No OS locales are required."""
import json
from pathlib import Path

TRANSLATIONS = Path(__file__).with_name("translations")
MONTHS = {
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
    "fr": "janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.".split(),
    "it": "gen feb mar apr mag giu lug ago set ott nov dic".split(),
}


def load_messages(*catalogs):
    result = {}
    for name in catalogs:
        messages = json.loads((TRANSLATIONS / f"{name}.json").read_text("utf-8"))
        for key, values in messages.items():
            if set(values) != {"fr", "it"} or not all(values.values()):
                raise ValueError(f"Missing translation in {name} for {key!r}")
            if key in result and values != result[key]:
                raise ValueError(f"Conflicting translations for {key!r}")
            result[key] = values
    return result


class Language:
    def __init__(self, code, page):
        self.code = code
        self.page = page
        suffix = "" if code == "en" else "-" + code
        self.cv = f"Massimiliano-Fantuzzi-CV{suffix}.pdf"

    def __call__(self, key, **values):
        pattern = key if self.code == "en" else messages[key][self.code]
        return pattern.format(**values) if values else pattern

    def number(self, count):
        sep = {"en": ",", "fr": "\u202f", "it": "."}[self.code]
        return f"{count:,}".replace(",", sep)

    def date(self, value, pattern):
        month = MONTHS[self.code][value.month - 1]
        return value.strftime(pattern.replace("%b", month))

    def percent(self, value):
        result = f"{value:.1f}"
        if self.code != "en":
            result = result.replace(".", ",")
        return result + ("\u202f%" if self.code == "fr" else "%")


EN = Language("en", "index.html")
LANGUAGES = (EN, Language("fr", "fr.html"), Language("it", "it.html"))
messages = load_messages("metrics", "insights")
