"""Text direction: Arabic runs right to left, everything else left to right."""

_ARABIC = ((0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF),
           (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))


def _arabic(ch: str) -> bool:
    """An Arabic-script letter; digits and punctuation such as ؟ are not strong."""
    if not ch.isalpha():
        return False
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in _ARABIC)


def has_arabic(s: str) -> bool:
    return any(_arabic(ch) for ch in s)


def text_dir(s: str) -> str:
    """'rtl' when the first strong letter is Arabic, else 'ltr'."""
    for ch in s:
        if _arabic(ch):
            return "rtl"
        if ch.isalpha():
            return "ltr"
    return "ltr"


def dir_attrs(s: str) -> str:
    """HTML attributes for a text element: dir, and lang="ar" when it holds Arabic."""
    lang = ' lang="ar"' if has_arabic(s) else ""
    return f' dir="{text_dir(s)}"{lang}'
