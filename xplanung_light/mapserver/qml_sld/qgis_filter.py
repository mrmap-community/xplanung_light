"""
Übersetzt die in den QML-Regeln vorkommenden QGIS-Filterausdrücke nach OGC-Filter (SLD 1.0).

Unterstützt: "feld", Zahlen, 'Text', NULL, =, !=, <>, <, >, <=, >=, AND, OR, NOT, IS [NOT] NULL,
LIKE, ILIKE, IN (...), try(...), to_string(...), Klammern.

Annahme: Attribute sind skalar (kein Array). Konstrukte, die nur für Listenattribute Sinn haben
("feld"[0], array_length, array(...), Geometriefunktionen), liefern in QGIS bei skalaren Werten
einen Fehler, den try() zu NULL macht, und gelten daher als nicht zutreffend. Sie werden als
"unbekannt" behandelt, was sich wie FALSE verhält.
"""
import re
import xml.etree.ElementTree as ET

NS_OGC = "http://www.opengis.net/ogc"


class Nicht(Exception):
    pass


# --- Tokenizer -------------------------------------------------------------------------------

TOKEN = re.compile(r"""
    \s*(?:
      (?P<str>'(?:[^']|'')*')
    | (?P<id>"(?:[^"]|"")*")
    | (?P<num>\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)
    | (?P<op><=|>=|<>|!=|\|\||[=<>(),\[\]+\-*/])
    | (?P<word>\$?[A-Za-z_][A-Za-z_0-9]*)
    )""", re.X)


def tokens(text):
    pos, out = 0, []
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S).strip()
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m or m.end() == pos:
            raise Nicht(f"Zeichen nicht lesbar: {text[pos:pos+10]!r}")
        pos = m.end()
        for art in ("str", "id", "num", "op", "word"):
            if m.group(art) is not None:
                out.append((art, m.group(art)))
    out.append(("end", ""))
    return out


# --- AST: Tupel. ("field", name) ("num", s) ("str", s) ("null",) ("cmp", op, a, b) ("and", [..]) ("or", [..])
#     ("not", x) ("isnull", x, negiert) ("like", x, muster, ignorecase) ("in", x, [werte])
#     ("const", True/False) ("unk",)

class Parser:
    def __init__(self, text):
        self.t = tokens(text)
        self.i = 0

    def peek(self):
        return self.t[self.i]

    def nimm(self):
        t = self.t[self.i]
        self.i += 1
        return t

    def wort(self, *w):
        k, v = self.peek()
        return k == "word" and v.lower() in w

    def op(self, *o):
        k, v = self.peek()
        return k == "op" and v in o

    def parse(self):
        e = self.oder()
        if self.peek()[0] != "end":
            raise Nicht("Rest nach Ausdruck")
        return e

    def oder(self):
        teile = [self.und()]
        while self.wort("or"):
            self.nimm(); teile.append(self.und())
        return teile[0] if len(teile) == 1 else ("or", teile)

    def und(self):
        teile = [self.nicht()]
        while self.wort("and"):
            self.nimm(); teile.append(self.nicht())
        return teile[0] if len(teile) == 1 else ("and", teile)

    def nicht(self):
        if self.wort("not"):
            self.nimm(); return ("not", self.nicht())
        return self.vergleich()

    def vergleich(self):
        a = self.summe()
        if self.op("=", "!=", "<>", "<", ">", "<=", ">="):
            o = self.nimm()[1]
            b = self.summe()
            return ("cmp", "!=" if o == "<>" else o, a, b)
        if self.wort("is"):
            self.nimm()
            neg = False
            if self.wort("not"):
                self.nimm(); neg = True
            if not self.wort("null"):
                b = self.summe()          # "a IS 'x'" ist in QGIS ein Gleichheitstest
                return ("cmp", "!=" if neg else "=", a, b)
            self.nimm()
            return ("isnull", a, neg)
        if self.wort("like", "ilike"):
            ign = self.nimm()[1].lower() == "ilike"
            b = self.summe()
            return ("like", a, b, ign)
        if self.wort("not") and self.t[self.i + 1][1].lower() in ("like", "ilike", "in"):
            self.nimm()
            return ("not", self.vergleich_rest(a))
        if self.wort("in"):
            return self.vergleich_rest(a)
        return a

    def vergleich_rest(self, a):
        if self.wort("in"):
            self.nimm()
            if not self.op("("):
                raise Nicht("IN ohne Klammer")
            self.nimm()
            werte = [self.summe()]
            while self.op(","):
                self.nimm(); werte.append(self.summe())
            if not self.op(")"):
                raise Nicht("IN nicht geschlossen")
            self.nimm()
            return ("in", a, werte)
        ign = self.nimm()[1].lower() == "ilike"
        return ("like", a, self.summe(), ign)

    def summe(self):
        a = self.atom()
        while self.op("+", "-", "*", "/", "||"):
            self.nimm(); self.atom(); a = ("unk",)   # Rechenausdrücke werden nicht übersetzt
        return a

    def atom(self):
        k, v = self.nimm()
        if k == "str":
            a = ("str", v[1:-1].replace("''", "'"))
        elif k == "id":
            a = ("field", v[1:-1].replace('""', '"'))
        elif k == "num":
            a = ("num", v)
        elif k == "op" and v == "(":
            a = self.oder()
            if not self.op(")"):
                raise Nicht("Klammer nicht geschlossen")
            self.nimm()
        elif k == "op" and v == "-":
            n = self.atom()
            a = ("num", "-" + n[1]) if n[0] == "num" else ("unk",)
        elif k == "word":
            low = v.lower()
            if low == "case":
                a = self.fall()
            elif low == "null":
                a = ("null",)
            elif low in ("true", "false"):
                a = ("const", low == "true")
            elif self.op("("):
                a = self.funktion(low)
            else:
                a = ("unk",)   # $geometry u. ä.
        else:
            raise Nicht(f"Unerwartet: {v!r}")
        while self.op("["):          # "feld"[0]: Listenzugriff
            self.nimm(); self.summe()
            if not self.op("]"):
                raise Nicht("] fehlt")
            self.nimm(); a = ("unk",)
        return a

    def fall(self):
        zweige, sonst = [], None
        while True:
            if self.wort("when"):
                self.nimm()
                bed = self.oder()
                if not self.wort("then"):
                    raise Nicht("THEN fehlt")
                self.nimm()
                zweige.append((bed, self.summe()))
            elif self.wort("else"):
                self.nimm(); sonst = self.summe()
            elif self.wort("end"):
                self.nimm(); break
            else:
                raise Nicht("CASE nicht lesbar")
        return ("case", zweige, sonst)

    def funktion(self, name):
        self.nimm()  # (
        args = []
        if not self.op(")"):
            args.append(self.oder())
            while self.op(","):
                self.nimm(); args.append(self.oder())
        if not self.op(")"):
            raise Nicht("Funktionsklammer")
        self.nimm()
        if name in ("try", "to_string") and len(args) >= 1:
            return args[0] if name == "to_string" else args[0]
        return ("unk",)


def _wahr(wert):
    """Ergebnis eines CASE-Zweiges als Bedingung: Zahl <> 0 bzw. nichtleerer Text ungleich '0'."""
    if wert is None:
        return False
    if wert[0] in ("num", "str"):
        try:
            return float(wert[1]) != 0
        except ValueError:
            return bool(wert[1])
    return False


def _nullfelder(v):
    """Felder, bei deren NULL-Wert die Bedingung sicher nicht zutrifft (QGIS: Zweig übersprungen)."""
    t = v[0]
    if t == "cmp":
        return {x[1] for x in (v[2], v[3]) if x[0] == "field"}
    if t in ("like",):
        return {v[1][1]} if v[1][0] == "field" else set()
    if t == "in":
        return {v[1][1]} if v[1][0] == "field" else set()
    if t == "and":
        r = set()
        for x in v[1]:
            r |= _nullfelder(x)
        return r
    if t == "or":
        mengen = [_nullfelder(x) for x in v[1]]
        return set.intersection(*mengen) if mengen else set()
    return set()


def _nicht_zugetroffen(v):
    """'Zweig nicht gewählt' - bei NULL-Attributen in OGC-Logik wäre NOT(NULL) unwahr, in CASE aber 'weiter'."""
    felder = sorted(_nullfelder(v))
    if not felder:
        return ("not", v)
    return ("or", [("not", v)] + [("isnull", ("field", f), False) for f in felder])


def case_zu_bedingung(n):
    """CASE ... END als Filter: trifft zu, wenn der gewählte Zweig einen wahren Wert liefert."""
    ausgeschlossen, oder = [], []
    for bed, wert in n[1]:
        v = vereinfache(bed)
        if _wahr(wert):
            oder.append(("and", ausgeschlossen + [v]) if ausgeschlossen else v)
        if v not in (("unk",), ("const", False)):
            ausgeschlossen = ausgeschlossen + [_nicht_zugetroffen(v)]
    if _wahr(n[2]):
        oder.append(("and", ausgeschlossen) if len(ausgeschlossen) > 1 else (ausgeschlossen[0] if ausgeschlossen else ("const", True)))
    if not oder:
        return ("const", False)
    return oder[0] if len(oder) == 1 else ("or", oder)


# --- Vereinfachen (unk verhält sich wie FALSE; Kleene-ähnlich) -------------------------------

def vereinfache(n):
    t = n[0]
    if t == "case":
        return vereinfache(case_zu_bedingung(n))
    if t in ("and", "or"):
        teile = [vereinfache(x) for x in n[1]]
        if t == "and":
            if any(x == ("unk",) or x == ("const", False) for x in teile):
                return ("unk",)
            teile = [x for x in teile if x != ("const", True)]
            if not teile:
                return ("const", True)
        else:
            teile = [x for x in teile if x not in (("unk",), ("const", False))]
            if any(x == ("const", True) for x in teile):
                return ("const", True)
            if not teile:
                return ("unk",)
        return teile[0] if len(teile) == 1 else (t, teile)
    if t == "not":
        x = vereinfache(n[1])
        if x == ("unk",):
            return x
        if x[0] == "const":
            return ("const", not x[1])
        return ("not", x)
    if t == "cmp":
        a, b = vereinfache(n[2]), vereinfache(n[3])
        if ("unk",) in (a, b):
            return ("unk",)
        return ("cmp", n[1], a, b)
    if t == "isnull":
        x = vereinfache(n[1])
        return ("unk",) if x == ("unk",) else ("isnull", x, n[2])
    if t == "like":
        a, b = vereinfache(n[1]), vereinfache(n[2])
        return ("unk",) if ("unk",) in (a, b) else ("like", a, b, n[3])
    if t == "in":
        a = vereinfache(n[1])
        return ("unk",) if a == ("unk",) else ("in", a, [vereinfache(x) for x in n[2]])
    return n


# --- OGC-Filter erzeugen ----------------------------------------------------------------------

def _o(tag, **attr):
    return ET.Element(f"{{{NS_OGC}}}{tag}", attr)


def _wert(n):
    if n[0] == "field":
        e = _o("PropertyName"); e.text = n[1]; return e
    if n[0] in ("num", "str"):
        e = _o("Literal"); e.text = n[1]; return e
    raise Nicht("Wert nicht darstellbar")


def zu_ogc(n):
    t = n[0]
    if t in ("and", "or"):
        e = _o("And" if t == "and" else "Or")
        for x in n[1]:
            e.append(zu_ogc(x))
        return e
    if t == "not":
        e = _o("Not"); e.append(zu_ogc(n[1])); return e
    if t == "cmp":
        a, b = n[2], n[3]
        if a[0] != "field" and b[0] == "field":   # Feld nach links
            a, b = b, a
            op = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}.get(n[1], n[1])
        else:
            op = n[1]
        tag = {"=": "PropertyIsEqualTo", "!=": "PropertyIsNotEqualTo", "<": "PropertyIsLessThan",
               ">": "PropertyIsGreaterThan", "<=": "PropertyIsLessThanOrEqualTo",
               ">=": "PropertyIsGreaterThanOrEqualTo"}[op]
        e = _o(tag)
        if n[2][0] == "null" or n[3][0] == "null":    # = NULL ist in SQL nie wahr
            raise Nicht("Vergleich mit NULL")
        e.append(_wert(a)); e.append(_wert(b))
        return e
    if t == "isnull":
        # PropertyIsNull kennt MapServer nicht (leerer Ausdruck = trifft auf alles zu). NULL gilt dort als
        # leerer Text, daher Vergleich mit "".
        e = _o("PropertyIsNotEqualTo" if n[2] else "PropertyIsEqualTo")
        e.append(_wert(n[1]))
        lit = _o("Literal"); lit.text = ""
        e.append(lit)
        return e
    if t == "like":
        e = _o("PropertyIsLike", wildCard="%", singleChar="_", escapeChar="\\",
               matchCase="false" if n[3] else "true")
        e.append(_wert(n[1])); e.append(_wert(n[2]))
        return e
    if t == "in":
        o = _o("Or")
        for w in n[2]:
            g = _o("PropertyIsEqualTo"); g.append(_wert(n[1])); g.append(_wert(w)); o.append(g)
        return o
    raise Nicht(f"Knoten {t}")


def uebersetze(text):
    """Liefert ('wahr', None) | ('nie', None) | ('filter', Element). Wirft Nicht bei Unlesbarem."""
    ast = vereinfache(Parser(text).parse())
    if ast == ("const", True):
        return "wahr", None
    if ast in (("unk",), ("const", False)):
        return "nie", None
    return "filter", zu_ogc(ast)


# --- MapServer-Ausdruck erzeugen ---------------------------------------------------------------

def _ms_str(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _ms_regex(muster):
    """SQL-LIKE-Muster -> POSIX-Regex."""
    out = "^"
    for z in muster:
        if z == "%":
            out += ".*"
        elif z == "_":
            out += "."
        elif z in ".^$*+?()[]{}|\\":
            out += "\\" + z
        else:
            out += z
    return out + "$"


def _ms_wert(n, numerisch=False):
    if n[0] == "field":
        return f"[{n[1]}]" if numerisch else f'"[{n[1]}]"'
    if n[0] == "num":
        return n[1] if numerisch else _ms_str(n[1])
    if n[0] == "str":
        return _ms_str(n[1])
    raise Nicht("Wert nicht darstellbar")


def zu_mapserver(n):
    t = n[0]
    if t in ("and", "or"):
        return "(" + (" AND " if t == "and" else " OR ").join(zu_mapserver(x) for x in n[1]) + ")"
    if t == "not":
        return "(NOT " + zu_mapserver(n[1]) + ")"
    if t == "cmp":
        a, b, op = n[2], n[3], n[1]
        if a[0] == "null" or b[0] == "null":
            raise Nicht("Vergleich mit NULL")
        ordnung = op in ("<", ">", "<=", ">=")
        return f"({_ms_wert(a, ordnung)} {'<>' if op == '!=' else op} {_ms_wert(b, ordnung)})"
    if t == "isnull":
        return f'({_ms_wert(n[1])} {"<>" if n[2] else "="} "")'
    if t == "like":
        if n[2][0] != "str":
            raise Nicht("LIKE mit Nicht-Text")
        return f'({_ms_wert(n[1])} {"~*" if n[3] else "~"} {_ms_str(_ms_regex(n[2][1]))})'
    if t == "in":
        return "(" + " OR ".join(f"({_ms_wert(n[1])} = {_ms_wert(w)})" for w in n[2]) + ")"
    raise Nicht(f"Knoten {t}")


def uebersetze_ms(text):
    """Wie uebersetze(), liefert aber ('filter', MapServer-Ausdruck)."""
    ast = vereinfache(Parser(text).parse())
    if ast == ("const", True):
        return "wahr", None
    if ast in (("unk",), ("const", False)):
        return "nie", None
    return "filter", zu_mapserver(ast)
