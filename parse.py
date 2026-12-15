import os, re, json, socket, datetime, warnings
warnings.filterwarnings("ignore")

# ── ФИКС СЕТИ: форсим IPv4 (лечит ConnectTimeout из-за IPv6 на раннере) ──
_orig = socket.getaddrinfo
def _v4(host, port, family=0, type=0, proto=0, flags=0):
    return _orig(host, port, socket.AF_INET, type, proto, flags)
socket.getaddrinfo = _v4

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import pdfplumber

BASE = "https://21chkt.ru/sites/default/files/files/Zamena"
DAYS = {
    "понедельник": f"{BASE}/1_ponedelnik.pdf",
    "вторник":     f"{BASE}/2_vtornik.pdf",
    "среда":       f"{BASE}/3_sreda.pdf",
    "четверг":     f"{BASE}/4_chetverg.pdf",
    "пятница":     f"{BASE}/5_pyatnica.pdf",
}
OUT = "raspisanie.json"

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
    "Accept": "application/pdf,*/*",
    "Accept-Language": "ru-RU,ru;q=0.9",
}

GROUP_RE = re.compile(r"\b([А-ЯЁ]{1,3}-\d{2,3})\b")
PAIR_RE  = re.compile(r"\b([1-7])\s*[\.\)]?\s*п\b", re.I)
CAB_RE   = re.compile(r"\b(\d{1,4}[А-Яа-я]?|\d{1,4}\.\d{1,2})\b")

def session():
    s = requests.Session()
    s.headers.update(HEADERS)
    s.verify = False
    r = Retry(total=4, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=r))
    s.mount("http://",  HTTPAdapter(max_retries=r))
    return s

def clean(x): return re.sub(r"\s+", " ", (x or "").strip())

def rows_of(page):
    rows = []
    for t in (page.extract_tables() or []):
        for r in t:
            rows.append([clean(c) for c in r])
    if not rows:  # fallback на текст
        for ln in (page.extract_text() or "").split("\n"):
            if ln.strip(): rows.append([clean(ln)])
    return rows

def parse_day(rows):
    res, cur_g, cur_p = {}, None, None
    for r in rows:
        cells = [c for c in r if c]
        if not cells: continue
        joined = " ".join(cells)
        g = GROUP_RE.search(joined)
        if g: cur_g = g.group(1); res.setdefault(cur_g, {})
        p = PAIR_RE.search(joined)
        if p: cur_p = p.group(1)
        if not cur_g or not cur_p: continue
        body = [c for c in cells
                if not GROUP_RE.fullmatch(c) and not PAIR_RE.search(c) and not c.isdigit()]
        subj = max(body, key=len) if body else "—"
        cab = next((CAB_RE.search(c).group(1) for c in cells if CAB_RE.search(c)), "")
        res[cur_g][cur_p] = {"subj": subj, "teacher": "", "cab": cab}
    return res

def main():
    s = session()
    out = {"updated": datetime.datetime.utcnow().isoformat() + "Z",
           "zvonki": {  # расписание звонков с сайта 21chkt.ru
               "125": [["8:00","9:30"],["9:50","11:20"],["11:50","13:20"],
                       ["13:30","15:00"],["15:30","17:00"],["17:10","18:40"],["18:50","20:20"]],
               "34":  [["8:00","9:30"],["9:50","11:20"],["11:50","13:20"],
                       ["14:10","15:40"],["16:00","17:30"],["17:40","19:10"],["19:20","20:50"]],
           },
           "days": {}}
    for day, url in DAYS.items():
        try:
            r = s.get(url, timeout=45)
            r.raise_for_status()
            with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                all_rows = []
                for pg in pdf.pages: all_rows += rows_of(pg)
            out["days"][day] = parse_day(all_rows)
            n = sum(len(v) for v in out["days"][day].values())
            print(f"[OK] {day}: групп={len(out['days'][day])}, пар={n}")
            if n == 0:  # парсинг не сработал — печатаем сырой текст для отладки
                txt = (pdfplumber.open(io.BytesIO(r.content)).pages[0].extract_text() or "")[:1500]
                print(f"--- RAW {day} (пришли мне это, если групп 0) ---\n{txt}")
        except Exception as e:
            print(f"[ERR] {day}: {type(e).__name__}: {e}")
            out["days"][day] = {}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("Готово →", OUT)

import io
if __name__ == "__main__":
    main()

