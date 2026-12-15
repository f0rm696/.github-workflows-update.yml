import io, re, json, socket, datetime, warnings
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
GROUP_RE = re.compile(r"^[А-Яа-яЁё]{1,4}-\d{2,3}$")
LAT2CYR = str.maketrans("ABEKMHOPCTYXaeopcyx", "АВЕКМНОРСТУХаеорсух")

def sess():
    s = requests.Session(); s.headers.update(HEADERS); s.verify = False
    r = Retry(total=2, backoff_factor=1, status_forcelist=[500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=r)); s.mount("http://", HTTPAdapter(max_retries=r))
    return s

def norm_group(g):
    g = re.sub(r"\s+", "", g or "").replace("–", "-").replace("—", "-")
    if GROUP_RE.match(g): return g
    g = re.sub(r"^[Il1І][OО0]", "Ю", g).translate(LAT2CYR)  # "IO-15" -> "Ю-15"
    return g if GROUP_RE.match(g) else None

def clean(s):
    return re.sub(r"\s+", " ", (s or "")).strip()

def fix_cab(a):
    a = clean(a)
    if re.fullmatch(r"[cCсС]\s*/\s*[3зЗ]", a): return "с/з"
    return a or "—"

def cell_lines(page, bbox):
    if not bbox: return []
    try: words = page.crop(bbox).extract_words(x_tolerance=1.5)
    except Exception: return []
    lines = []
    for w in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if lines and abs(w["top"] - lines[-1][0]) <= 2.5: lines[-1][1].append(w["text"])
        else: lines.append([w["top"], [w["text"]]])
    return [(y, " ".join(ws)) for y, ws in lines]

def parse_row(page, trow, cells, cur, res, last_pr):
    g0 = clean(cells[0])
    if "группа" in g0.lower() or "№" in (cells[1] or ""): return cur, last_pr
    g = norm_group(g0)
    if g: cur = g
    if not cur: return cur, last_pr
    pairs = []
    for n in re.findall(r"\d+", cells[1] or ""):
        n = int(n)
        if 1 <= n <= 7 and n not in pairs: pairs.append(n)
    subj, teach, cab = clean(cells[2]), clean(cells[3]), fix_cab(cells[4])
    if not pairs:  # практика без номера пары
        if not (subj or teach or cab != "—"): return cur, last_pr
        d = res.setdefault(cur, {})
        if last_pr == cur and d.get("1", {}).get("practice"):
            d["1"]["subj"] = clean(d["1"]["subj"] + " " + subj)
            d["1"]["teacher"] = d["1"]["teacher"] or teach
            if d["1"]["cab"] == "—": d["1"]["cab"] = cab
        else:
            d["1"] = {"subj": subj or "—", "teacher": teach, "cab": cab, "practice": True}
        return cur, cur
    d = res.setdefault(cur, {})
    if len(pairs) == 1:
        d[str(pairs[0])] = {"subj": subj or "—", "teacher": teach, "cab": cab}
        return cur, None
    # несколько пар в одной строке — раскладываем по строкам ячеек
    bboxes = list(trow.cells) + [None] * (5 - len(trow.cells))
    anchors = [(y, int(re.search(r"\d+", t).group()))
               for y, t in cell_lines(page, bboxes[1]) if re.search(r"\d+", t)]
    anchors = [(y, n) for y, n in anchors if n in pairs]
    buckets = {p: [[], [], []] for p in pairs}
    for ci, idx in enumerate((2, 3, 4)):
        lines = cell_lines(page, bboxes[idx])
        if len(lines) == len(pairs):
            for p, (_, t) in zip(pairs, lines): buckets[p][ci].append(t)
        elif len(lines) == 1:
            for p in pairs: buckets[p][ci].append(lines[0][1])
        elif lines:
            for i, (y, t) in enumerate(lines):
                if anchors:
                    p = pairs[0]
                    for ay, ap in anchors:
                        if ay <= y + 3: p = ap
                else:
                    p = pairs[min(i * len(pairs) // len(lines), len(pairs) - 1)]
                buckets[p][ci].append(t)
    for p in pairs:
        d[str(p)] = {"subj": " ".join(buckets[p][0]) or "—",
                     "teacher": " ".join(buckets[p][1]),
                     "cab": fix_cab(" ".join(buckets[p][2]))}
    return cur, None

def parse_page(page, cur, res, last_pr):
    tables = page.find_tables()
    if not tables:
        tables = page.find_tables({"vertical_strategy": "text", "horizontal_strategy": "text"})
    for tb in tables:
        for cells, trow in zip(tb.extract(), tb.rows):
            cells = (list(cells) + [None] * 5)[:5]
            cur, last_pr = parse_row(page, trow, cells, cur, res, last_pr)
    return cur, last_pr

def main():
    print("Старт...", flush=True)
    s = sess()
    out = {"updated": datetime.datetime.utcnow().isoformat() + "Z",
           "zvonki": {"125": [["8:00","9:30"],["9:50","11:20"],["11:50","13:20"],["13:30","15:00"],
                              ["15:30","17:00"],["17:10","18:40"],["18:50","20:20"]],
                      "34": [["8:00","9:30"],["9:50","11:20"],["11:50","13:20"],["14:10","15:40"],
                             ["16:00","17:30"],["17:40","19:10"],["19:20","20:50"]]},
           "days": {}}
    for day, url in DAYS.items():
        print(f"Скачиваю {day}...", flush=True)
        try:
            r = s.get(url, timeout=20); r.raise_for_status()
            print(f"  Получено {len(r.content)} байт", flush=True)
            with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                print(f"  Страниц: {len(pdf.pages)}", flush=True)
                d = {}; cur = None; last_pr = None
                for i, pg in enumerate(pdf.pages):
                    cur, last_pr = parse_page(pg, cur, d, last_pr)
                    print(f"  Стр.{i+1}: групп={len(d)}", flush=True)
                if not d:
                    print("[DBG] сырой текст:", flush=True)
                    print((pdf.pages[0].extract_text() or "")[:2000], flush=True)
            out["days"][day] = d
            print(f"[OK] {day}: групп={len(d)}", flush=True)
        except Exception as e:
            print(f"[ERR] {day}: {type(e).__name__}: {e}", flush=True)
            out["days"][day] = {}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Готово →", OUT, flush=True)

if __name__ == "__main__": main()
