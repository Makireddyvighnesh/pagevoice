"""Turn clipboard HTML into ordered prose with silent, navigable headings."""

import re
from dataclasses import dataclass

OMIT = """
head, nav, aside, footer, script, style, noscript, button, form, input, label,
figure, figcaption, svg, canvas, video, audio, iframe, picture, table, pre,
[hidden], [aria-hidden=true], [role=navigation], [role=complementary],
[role=banner], [role=contentinfo], [role=doc-footnote], [role=doc-endnotes],
[role=doc-noteref], [role=toolbar], [role=dialog], [data-typography=article-note],
.katex-html, annotation, annotation-xml, sup:has(a[href^="#"])
"""
NOISE = re.compile(
    r"(?:^|[\W_])(?:caption|figcaption|imagecaption|photocaption|wp-caption-text|toc|sidebar|table[-_]?of[-_]?contents|"
    r"sidenotes?|footnotes?|endnotes?|marginnote|byline|post-meta|breadcrumbs?|"
    r"newsletter|subscribe|advertisement|social-share|related-posts|comments|sr-only|"
    r"visually-hidden|screen-reader-text)(?:$|[\W_])",
    re.I,
)
END = re.compile(
    r"(?:references|bibliography|footnotes|endnotes|citations?|further reading|"
    r"related (?:posts|articles)|comments|how to cite|cite this (?:post|article))\s*:?",
    re.I,
)
HEADING = {"h1", "h2", "h3", "h4", "h5", "h6"}
BLOCKS = HEADING | {
    "p",
    "li",
    "blockquote",
    "dd",
    "dt",
    "div",
    "section",
    "ul",
    "ol",
    "article",
    "main",
    "header",
    "body",
    "html",
}


@dataclass(frozen=True)
class Paragraph:
    text: str
    section: str = ""


def compact(text):
    return " ".join(text.replace("\u200b", "").replace("\xad", "").split())


def math_text(tag):
    """Keep one accessible rendering, including exponents lost by get_text()."""
    from bs4 import Tag

    parts = [math_text(child) for child in tag.children if isinstance(child, Tag)]
    if not parts:
        return tag.get_text(strip=True)
    if tag.name == "msup" and len(parts) == 2:
        return f"{parts[0]}^{parts[1]}"
    if tag.name == "msub" and len(parts) == 2:
        return f"{parts[0]}_{parts[1]}"
    if tag.name == "msubsup" and len(parts) == 3:
        return f"{parts[0]}_{parts[1]}^{parts[2]}"
    if tag.name == "mfrac" and len(parts) == 2:
        return "/".join(parts)
    return "".join(parts)


def prune(soup):
    for node in soup.select(OMIT):
        if node.parent:
            node.decompose()
    for node in soup.find_all(True):
        if not node.parent:
            continue
        names = " ".join([node.get("id", ""), *node.get("class", [])])
        if NOISE.search(names) or re.search(r"display:\s*none\b", node.get("style", ""), re.I):
            node.decompose()
        elif node.name == "br":
            node.replace_with("\n")
        elif node.name == "math":
            node.replace_with(math_text(node))
        elif node.name == "sup" and re.fullmatch(r"\[?\d+\]?", node.get_text(strip=True)):
            if not str(node.previous_sibling or "").rstrip()[-1:].isdigit():
                node.decompose()


def prose_root(soup):
    def score(root):
        return sum(len(p.get_text(strip=True)) for p in root.find_all("p"))

    main = soup.select_one("main, [role=main]") or soup.body or soup
    candidates = main.select(
        "article, [role=article], [itemprop=articleBody], .post-content, .entry-content"
    )
    if candidates:
        best = max(candidates, key=score)
        if score(best) >= 0.45 * score(main):
            return best
    return main


def blocks(parent):
    """Yield direct prose before and after nested blocks in document order."""
    from bs4 import Comment, NavigableString

    buffer = []
    for child in parent.children:
        if isinstance(child, Comment):
            continue
        if isinstance(child, NavigableString):
            buffer.append(str(child))
        elif child.name not in BLOCKS:
            buffer.append(child.get_text())
        else:
            if buffer:
                yield parent, compact("".join(buffer))
                buffer.clear()
            yield from blocks(child)
    if buffer:
        yield parent, compact("".join(buffer))


# Browsers can copy both the accessible magnitude and the signed visual value.
# Restrict the repair to an isolated number followed by its signed rendering.
MATH_ECHO = re.compile(
    r"(?m)^[ \t]*(?:[−-]\s*)?(?P<value>\d+(?:\.\d+)?)[ \t]*\n"
    r"[ \t]*(?P<sign>[−-])[ \t]*(?P=value)(?=[,;:!?]|\.(?!\d)|\s|$)"
)


def repair_math_echo(match):
    # Keep signed pairs in numeric lists. Only repair a break inside prose.
    source = match.string
    before = source[source.rfind("\n", 0, max(0, match.start() - 1)) + 1 : match.start()].strip()
    if not re.search(r"[a-zA-Z]$", before):
        return match[0]
    return match["sign"] + match["value"]


def selected_paragraphs(html, text):
    """Keep intentional selections, including captions. Never read surrounding HTML."""
    if html and b"<math" in html:
        start = re.search(rb"StartFragment:(\d+)", html[:1024])
        end = re.search(rb"EndFragment:(\d+)", html[:1024])
        if start and end and 0 <= int(start[1]) < int(end[1]) <= len(html):
            from bs4 import BeautifulSoup

            fragment = html[int(start[1]) : int(end[1])].decode("utf-8", "replace")
            soup = BeautifulSoup(fragment, "html.parser")
            if soup.find("math"):
                for node in soup.select("annotation, annotation-xml, .katex-html, script, style"):
                    node.decompose()
                for node in soup.find_all("math"):
                    node.replace_with(math_text(node))
                cleaned = "\n".join(
                    re.sub(r" +(?=[.,!?;:])", "", line) for _, line in blocks(soup) if line
                )
                # Some editors mark the entire document as the fragment.
                # Use it only if all the surrounding prose matches the selection.
                if (
                    cleaned
                    and re.findall(r"[a-zA-Z]+", cleaned) == re.findall(r"[a-zA-Z]+", text)
                    and len(re.findall(r"\d", cleaned)) <= len(re.findall(r"\d", text))
                ):
                    text = cleaned
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = MATH_ECHO.sub(repair_math_echo, text)
    lines = []
    for line in text.split("\n"):
        part = compact(line)
        if not part:
            lines.append("")
        elif (
            lines
            and lines[-1]
            and (
                re.match(r"^[,;:!?]", part)
                or (
                    not re.search(r"""[.!?:;”'"]$""", lines[-1])
                    and (part[0].islower() or re.match(r"^[−-]?\d", part))
                    and not re.fullmatch(r"[−-]?\d+(?:\.\d+)?", lines[-1])
                )
            )
        ):
            lines[-1] += ("" if part[0] in ",;:!?" else " ") + part
        else:
            lines.append(part)
    return [Paragraph(line) for line in lines if line]


def paragraphs(html, text, *, selection=False):
    if selection:
        return selected_paragraphs(html, text)
    if not html:
        return plain_article(text)
    from bs4 import BeautifulSoup

    # CF_HTML byte offsets refer to UTF-8. Keep the HTML context around the
    # fragment, since the first paragraph can start outside StartFragment.
    source = html.decode("utf-8", "replace").strip("\x00")
    if source.startswith("Version:") and "<" in source:
        source = source[source.index("<") :]
    soup = BeautifulSoup(source, "html.parser")
    prune(soup)
    root = prose_root(soup)
    result = []
    section = ""
    for node, content in blocks(root):
        if not content:
            continue
        if node.name in HEADING:
            if result and END.fullmatch(content):
                break
            if node.name != "h1":
                section = content
            continue
        if node.name == "header" or (
            node.find_parent("header") and not node.find_parent("article")
        ):
            continue
        links = sum(len(compact(a.get_text())) for a in node.find_all("a", recursive=False))
        if links >= len(content) * 0.85 and len(content) < 180:
            continue
        if re.match(
            r"^(?:fig(?:ure)?\.?|table|image|photo)\s*(?:\d+[a-z]?\s*[:.—-]|credit:)", content, re.I
        ):
            continue
        if (
            node.name in {"div", "section"}
            and len(content) < 65
            and not re.search(r"[.!?]$", content)
        ):
            continue
        if result and result[-1].text == content:
            continue
        result.append(Paragraph(re.sub(r" +(?=[.,!?;:])", "", content), section))
    if not result and not root.find(list(HEADING) + ["a", "p", "li"]) and root.get_text(strip=True):
        return plain_article(root.get_text(" ", strip=True))
    return result


def plain_article(text):
    lines = [compact(line) for line in text.splitlines() if line.strip()]
    # In text-only copies, strip a dense menu before the first prose paragraph.
    first = next(
        (i for i, line in enumerate(lines) if len(line) > 100 and re.search(r"[.!?]", line)), 0
    )
    if first >= 4 and all(len(s) < 90 and not s.endswith((".", "!", "?")) for s in lines[:first]):
        lines = lines[first:]
    return [Paragraph(line) for line in lines]
