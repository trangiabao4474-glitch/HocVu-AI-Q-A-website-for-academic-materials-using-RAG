"""Preserve Vietnamese accents for indexing and excerpts."""

import re
import unicodedata

STOPWORDS = set(
    """
à ạ ấy bạn bị bởi các cái cần cho chưa có của cùng cũng đã đang đây để đến đều đó được em
gì hay hãy hỏi khi không là làm lại lên mà mình mọi một nào này nên nếu nhé nhỉ như nhưng
những nơi ở phải qua ra rằng rồi sao sẽ tại thế theo thì thôi tôi trên trong từ từng và vào
vậy về vì với vừa xin ơi nha ở đâu mấy vậy
""".split()
)


def normalize(text: str) -> str:
    # Some embedded fonts map the hyphen in form IDs such as HV-BL01 to U+00AD.
    text = unicodedata.normalize("NFC", text).replace("\u00ad", "-")
    return re.sub(r"[^\S\n]+", " ", text).strip()


def tokens(text: str) -> list[str]:
    text = re.sub(r"\bbao\s+(nhiêu|lâu)\b", " ", normalize(text).lower())
    return [term for term in re.findall(r"[^\W_]+", text) if term not in STOPWORDS]
