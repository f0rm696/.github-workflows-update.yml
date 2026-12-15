import io, re, os, json, socket, datetime, warnings, bisect
warnings.filterwarnings("ignore")

_orig = socket.getaddrinfo
def _v4(h, p, f=0, t=0, pr=0, fl=0): return _orig(h, p, socket.AF_INET, t, pr, fl)
socket.getaddrinfo = _v4

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import pdfplumber

BASE = "https://21chkt.ru/sites/default/files/files/Zamena"
DAYS = {"понедельник": f"{BASE}/1_ponedelnik.pdf", "вторник": f"{BASE}/2_vtornik.pdf",
        "среда": f"{BASE}/3_sreda.pdf", "четверг": f"{BASE}/4_chetverg.pdf",
        "пятница": f"{BASE}/5_pyatnica.pdf"}
OUT = "raspisanie.json"
HEADERS = {"User-Agent": "Mozilla/5.0 Chrome/124", "Accept": "application/pdf"}

GROUP_RE = re.compile(r"^[A-Za-zА-Яа-яЁё]{1,4}\s*-\s*\d{2,3}$")
NAME_RE  = re.compile(r"[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)?\s+[А-ЯЁ]\.[А-ЯЁ]\.?")
LOOK = {"A":"А","B":"В","E":"Е","K":"К","M":"М","H":"Н","O":"О","P":"Р","C":"С","T":"Т","X":"Х"}

def norm_group(t):
    t = t.replace(" ", "")
    if t.upper().startswith("IO-"): return "Ю-" + t[3:]
    return "".join(LOOK.get(c, c) for c in t)

def sess():
    s = requests.Session(); s.headers.update(HEADERS); s.verify = False
    r = Retry(total=3, backoff_factor=1, status_forcelist=[500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=r)); s.mount("http://", HTTPAdapter(max_retries=r))
    return s

def rows_of(words, tol=3):
    rows, cur, last = [], [], None
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        if last is None or abs(w["top"] - last) <= tol:
            cur.append(w); last = w["top"] if last is None else last
        else:
            rows.append(cur); cur = [w]; last = w["top"]
    if cur: rows.append(cur)
    return rows

def find_bounds(words):
    g = p = s = t = c = None
    for w in words:
        tx = w["text"].lower()
        if g is None and tx.startswith("группа"): g = w["x0"]
        if p is None and tx.startswith("№"): p = w["x0"]
        if s is None and ("дисциплина" in tx or "мдк" in tx): s = w["x0"]
        if t is None and ("преподавателя" in tx or "фио" in tx): t = w["x0"]
        if c is None and tx.startswith("ауд"): c = w["x0"]
    if None in (g, p, s, t, c): return None
    return sorted([g, p, s, t, c])

def col_of(x0, bounds):
    return max(0, min(4, bisect.bisect_right(bounds, x0 + 2) - 1))

def split_subj(text, k):
    if k <= 1: return [text]
    toks, segs, cur = text.split(), [], []
    for tok in toks:
        if cur and tok[:1].isupper() and len(segs) < k - 1:
            segs.append(" ".join(cur)); cur = [tok]
        else:
            cur.append(tok)
    segs.append(" ".join(cur))
    while len(segs) < k: segs.append("")
    return segs[:k]

def clean(subj, teacher, cab):
    subj = re.sub(r"\s+", " ", subj).strip()
    teacher = re.sub(r"\s+", " ", teacher).strip()
    cab = re.sub(r"\s+", " ", cab).strip() or "-"
    if not subj and teacher: subj = "Замена преподавателя"
    if not subj: subj = "-"
    return {"subj": subj, "teacher": teacher, "cab": cab}

def parse_page(page, bounds):
    words = page.extract_words(keep_blank_chars=False)
    if not words: return {}, bounds
    nb = find_bounds(words)
    if nb: bounds = nb
    if not bounds: return {}, bounds
    res, cur, last_pair = {}, None, None
    for row in rows_of(words):
        cells = ["", "", "", "", ""]
        for w in sorted(row, key=lambda w: w["x0"]):
            i = col_of(w["x0"], bounds)
            cells[i] += (" " if cells[i] else "") + w["text"]
        g, pcell, subj, teach, cab = [c.strip() for c in cells]
        if GROUP_RE.match(g): cur = norm_group(g)
        if not cur: continue
        pairs = re.findall(r"[1-7]", pcell)
        if not pairs:
            if subj and "практика" in subj.lower():
                res.setdefault(cur, {})["practice"] = clean(subj, teach, cab)
            elif subj and last_pair:
                res[cur][last_pair]["subj"] = (res[cur][last_pair]["subj"] + " " + subj).strip()
            continue
        res.setdefault(cur, {})
        if len(pairs) == 1:
            res[cur][pairs[0]] = clean(subj, teach, cab); last_pair = pairs[0]
        else:
            k = len(pairs)
            names = NAME_RE.findall(teach) or [teach] * k
            cabs = re.split(r"[\s,;]+", cab) or [cab] * k
            subs = split_subj(subj, k)
            for i, pr in enumerate(pairs):
                res[cur][pr] = clean(subs[i], names[i] if i < len(names) else teach,
                                     cabs[i] if i < len(cabs) else cab)
            last_pair = pairs[-1]
    return res, bounds

def main():
    print("Старт...", flush=True)
    old = {}
    if os.path.exists(OUT):
        try: old = json.load(open(OUT, encoding="utf-8")).get("days", {})
        except Exception as e: print("[WARN] старый json:", e, flush=True)
    s = sess()
    out = {"updated": datetime.datetime.utcnow().isoformat() + "Z",
           "zvonki": {"125": [["8:00","9:30"],["9:50","11:20"],["11:50","13:20"],["13:30","15:00"],
                              ["15:30","17:00"],["17:10","18:40"],["18:50","20:20"]],
                      "34": [["8:00","9:30"],["9:50","11:20"],["11:50","13:20"],["14:10","15:40"],
                             ["16:00","17:30"],["17:40","19:10"],["19:20","20:50"]]},
           "days": {}}
    for day, url in DAYS.items():
        print(f"Скачиваю {day}...", flush=True)
        d, bounds = {}, None
        try:
            r = s.get(url, timeout=25); r.raise_for_status()
            print(f"  {len(r.content)} байт", flush=True)
            with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                for i, pg in enumerate(pdf.pages):
                    pr, bounds = parse_page(pg, bounds)
                    for k, v in pr.items(): d.setdefault(k, {}).update(v)
                    print(f"  стр.{i+1}: групп={len(pr)}", flush=True)
        except Exception as e:
            print(f"[ERR] {day}: {type(e).__name__}: {e}", flush=True)
        if sum(len(v) for v in d.values()) == 0:
            d = old.get(day, {})
            print(f"[KEEP] {day}: прошлые данные ({len(d)} групп)", flush=True)
        else:
            print(f"[OK] {day}: групп={len(d)}", flush=True)
        out["days"][day] = d
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Готово →", OUT, flush=True)

if __name__ == "__main__": main()
