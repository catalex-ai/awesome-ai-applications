"""Take secrets out of text before the agent sees it. Line numbers stay the same."""
import re

GONE = "[secret removed]"
NAMES = r"(?:password|passwd|passphrase|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|credential)[\w.-]{0,40}"
KNOWN = re.compile(r"""
    gh[pousr]_[A-Za-z0-9]{20,} | github_pat_\w{20,} | glpat-[\w-]{16,} | xox[a-z]-[\w-]{10,} | xapp-[\w-]{10,} | hooks\.slack\.com/services/[\w/]+
  | \bsk-(?=[\w-]*\d)[\w-]{20,} | \b[spr]k_(?:live|test)_\w{10,} | whsec_\w{16,} | \b(?:AKIA|ASIA)[0-9A-Z]{16}\b | \bAIza[\w-]{30,} | \bya29\.[\w.-]{20,}
  | \bnpm_[A-Za-z0-9]{30,} | \bhf_[A-Za-z0-9]{30,} | \bSG\.[\w-]{16,}\.[\w-]{16,} | \beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]* """, re.X)
ADDRESS = re.compile(r"(\b[a-z][a-z0-9+.-]{0,20}://[^\s:/@]*:)[^\s/@]+(@)", re.I)
HEADER = re.compile(r"\b(authorization|cookie)(\s*[:=]\s*)(?![\"'\\]).+", re.I)
BEARER = re.compile(r"\b(bearer|basic)\s+[\w.~+/=-]{12,}", re.I)
QUOTED = re.compile(rf"((?:{NAMES}|authorization|cookie)\\?[\"']?\s*(?::=|=>|[:=])\s*)(\\?[\"'`])(?:(?!\2)(?:\\.|.)){{4,}}\2", re.I)
PLAIN = re.compile(rf"({NAMES}(?:\\?[\"']?\s*[:=]\s*|>))(?!\\?[\"'`]?\[secret)(\\?[\"']?)[^\s\"',;&}}<]+", re.I)
FLAG = re.compile(rf"(--(?:[a-z]+-)?{NAMES}\s+)[^\s-]\S*", re.I)
OPEN, CLOSE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY[A-Z ]*-----"), re.compile(r"-----END [A-Z ]*PRIVATE KEY[A-Z ]*-----")
LONGEST_KEY = 200


def lines(source, plain=True):
    """Clean line by line. plain=True also takes bare values, as in logs and settings: password=abc.
    In code that would hide ordinary lines such as token = read(), so there only quoted values go."""
    inside = 0
    for line in source:
        if inside:
            inside = 0 if CLOSE.search(line) else inside - 1
            yield GONE
            continue
        start = OPEN.search(line)
        if start:
            end = CLOSE.search(line, start.end())
            inside = 0 if end else LONGEST_KEY
            line = line[:start.start()] + GONE + (line[end.end():] if end else "")
        line = ADDRESS.sub(rf"\1{GONE}\2", KNOWN.sub(GONE, line))
        line = BEARER.sub(rf"\1 {GONE}", line)
        line = QUOTED.sub(rf"\1\2{GONE}\2", line)
        if plain:
            line = FLAG.sub(rf"\1{GONE}", PLAIN.sub(rf"\1\2{GONE}", HEADER.sub(rf"\1\2{GONE}", line)))
        yield line


def text(value, plain=True):
    return "\n".join(lines(value.split("\n"), plain))
