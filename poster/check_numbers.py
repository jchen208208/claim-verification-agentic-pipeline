"""Check that every number on the poster comes from the paper.

Reads poster/build/dom.html, the page as Chrome rendered it (written by render.sh), so the check
sees exactly what is printed.

Three checks:
  1. Every number in the visible text appears in paper/numbers.tex or paper/workshop.tex.
     This is a transcription check: it catches a typo, not a number put in the wrong place.
  2. Every element marked data-macro="<name>" shows exactly the value of that numbers.tex macro.
     This is the stronger check: it catches a real number put in the wrong cell.
  3. Every example claim is quoted exactly from FinDVer/data/test.json, with its real label.

Elements marked data-nocheck (section numbers, affiliation marks) are skipped and listed.
Exits 1 on any failure.
"""
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOM = ROOT / "poster" / "build" / "dom.html"
NUMBERS = ROOT / "paper" / "numbers.tex"
PAPER = ROOT / "paper" / "workshop.tex"
TEST = ROOT / "FinDVer" / "data" / "test.json"

NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
# Values true by definition, not measurements. Each one is printed when the check runs.
DEFINITIONAL = {"100": "cloud only sends 100% of claims to the cloud"}
VOID = {"br", "img", "meta", "link", "hr", "input", "source", "wbr"}


def norm(tok):
    return tok.replace(",", "").rstrip(".")


def numbers_in(text):
    return {norm(t) for t in NUM.findall(text.replace("{,}", ","))}


def first_number(text):
    m = NUM.search(text.replace("{,}", ","))
    return norm(m.group(0)) if m else None


class Page(HTMLParser):
    """Collects visible text (skipping script/style, data-nocheck and data-example subtrees)
    and the text of every data-macro element."""

    def __init__(self):
        super().__init__()
        self.stack = []        # one (tag, skip, macro) per open element
        self.chunks, self.skipped = [], []
        self.macro_text = []   # [macro name, text] per data-macro element

    def skipping(self):
        return any(skip for _, skip, _ in self.stack)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        skip = tag in ("script", "style") or "data-nocheck" in a or "data-example" in a
        if "data-nocheck" in a and not self.skipping():
            self.skipped.append(a["data-nocheck"])
        if tag in VOID:
            return
        macro = None
        if "data-macro" in a or "data-diff" in a:
            self.macro_text.append([a.get("data-macro") or "diff:" + a["data-diff"], ""])
            macro = len(self.macro_text) - 1
        self.stack.append((tag, skip, macro))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.skipping():
            return
        self.chunks.append(data)
        for _, _, macro in self.stack:
            if macro is not None:
                self.macro_text[macro][1] += data


def examples(dom):
    for m in re.finditer(r'<div class="example" data-example="([^"]+)">([\s\S]*?)</div>', dom):
        # unescape first, so a non-breaking space counts as an ordinary space in the quote
        yield m.group(1), " ".join(html.unescape(re.sub(r"<[^>]+>", " ", m.group(2))).split())


def macros(tex):
    return dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*?)\}\s*(?:%|$)", tex, re.M))


def main():
    dom = DOM.read_text()
    tex_numbers = NUMBERS.read_text()
    allowed = numbers_in(tex_numbers) | numbers_in(PAPER.read_text())
    M = macros(tex_numbers)
    fails = []

    page = Page()
    page.feed(dom)
    text = " ".join(" ".join(page.chunks).split())

    # 2b. every data-diff="A-B" element shows macro A minus macro B, to one decimal.
    #     A difference is derived, not printed in the paper, so it is allowed in check 1 only
    #     after it passes here.
    for name, shown in page.macro_text:
        if not name.startswith("diff:"):
            continue
        a_name, b_name = name[5:].split("-")
        if a_name not in M or b_name not in M:
            fails.append(f"{name}: macro not defined in numbers.tex")
            continue
        want = round(float(first_number(M[a_name])) - float(first_number(M[b_name])), 1)
        sign = -1 if re.search(r"[\u2212-]\s*\d", shown) else 1
        got = sign * float(first_number(shown))
        if abs(got - want) > 1e-9:
            fails.append(f"{name}: poster shows '{shown.strip()}', macros give {want:+.1f}")
        else:
            allowed.add(first_number(shown))
            print(f"2b. {a_name} - {b_name} = {want:+.1f}, matches the poster")

    # 1. every visible number traces to the paper
    found = sorted(numbers_in(text), key=float)
    missing = [n for n in found if n not in allowed and n not in DEFINITIONAL]
    print(f"1. {len(found)} distinct numbers in the visible text, {len(missing)} not in the paper")
    for n in missing:
        fails.append(f"number {n} on the poster is not in numbers.tex or workshop.tex")
    print(f"   skipped as non-claims: {sorted(set(page.skipped))}")
    for n in found:
        if n in DEFINITIONAL and n not in allowed:
            print(f"   allowed by definition: {n} ({DEFINITIONAL[n]})")

    # 2. every data-macro element shows exactly its macro's value
    for name, shown in page.macro_text:
        if name.startswith("diff:"):
            continue
        if name not in M:
            fails.append(f"data-macro {name} is not defined in numbers.tex")
        elif first_number(shown) != first_number(M[name]):
            fails.append(f"{name}: poster shows '{shown.strip()}', numbers.tex says '{M[name]}'")
    tagged = len([n for n, _ in page.macro_text if not n.startswith("diff:")])
    print(f"2. {tagged} tagged numbers checked against their named macros "
          f"({len({n for n, _ in page.macro_text if not n.startswith("diff:")})} distinct macros)")

    # 3. every example claim is real and correctly labelled
    records = {e["example_id"]: e for e in json.loads(TEST.read_text())}
    # compare numbers with units attached, so "35%" cannot match an unrelated "Paragraph 35"
    unit = re.compile(r"\$?\d[\d,]*(?:\.\d+)?%?")
    for ex_id, ex_text in examples(dom):
        rec = records.get(ex_id)
        if rec is None:
            fails.append(f"example {ex_id} not found in test.json")
            continue
        expl = rec.get("explanation") or rec.get("explaination") or ""
        if rec["statement"] not in ex_text:
            fails.append(f"example {ex_id}: claim is not quoted exactly")
        label = "Entailed." if rec["entailment_label"] else "Refuted."
        if label not in ex_text:
            fails.append(f"example {ex_id}: verdict should be {label}")
        for n in set(unit.findall(ex_text)) - set(unit.findall(rec["statement"])):
            if n not in set(unit.findall(expl)):
                fails.append(f"example {ex_id}: number {n} is not in the claim or its explanation")
        print(f"3. example {ex_id}: quoted exactly, label {label}, numbers traced to the record")

    if fails:
        print("\nFAIL")
        for f in fails:
            print("  -", f)
        sys.exit(1)
    print("\nPASS")


if __name__ == "__main__":
    main()
