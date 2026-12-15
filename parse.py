import io, re, json, socket, datetime, statistics, warnings
warnings.filterwarnings("ignore")

# ── форсим IPv4 (лечит ConnectTimeout из-за IPv6 на раннере) ──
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
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124 Safari/537.36",
           "Accept": "application/pdf,*/*", "Accept-Language": "ru-RU,ru;q=0.9"}

GROUP_RE = re.compile(r"^[А-Яа-яЁё]{1,4}\s*-\s*\d{2,3}$")
PAIR_RE  = re.compile(r"^[1-7]$")
PW_RE    = re.compile(r"^п\.?$", re.I)
INIT_RE  = re.compile(r"[А-ЯЁ]\.[А-ЯЁ]\.")
AUD_RE   = re.compile(r"^[-–—]$|^с/з$|^\d{2,4}[А-Яа-я]?(?:[,;]\d{2,4}[А-Яа-ya-z]?)*$")

def sess():
    s = requests.Session(); s.headers.update(HEADERS); s.verify = False
    r = Retry(total=4, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=r)); s.mount("http://", HTTPAdapter(max_retries=r))
    return s

def merge_hyphen(words):
    """склеивает 'Л-'+'31' -> 'Л-31'"""
    out = []
    for w in words:
        if out and out[-1]["text"].endswith("-") and w["text"][:1].isdigit() \
           and abs(w["top"] - out[-1]["top"]) < 2 and 0 <= w["x0"] - out[-1]["x1"] < 6:
            out[-1]["text"] += w["text"]; out[-1]["x1"] = w["x1"]
        else:
            out.append(dict(w))
    return out

def rows_of(words, tol=3):
    rows = []; cur = []; last = None
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        if last is None or abs(w["top"] - last) <= tol:
            cur.append(w); last = w["top"] if last is None else last
        else:
            rows.append(sorted(cur, key=lambda w: w["x0"])); cur = [w]; last = w["top"]
    if cur: rows.append(sorted(cur, key=lambda w: w["x0"]))
    return rows

def parse_row(row, cur_group):
    """одна y-строка таблицы -> (cur_group, запись)"""
    toks = [w["text"] for w in row]
    if not toks: return cur_group, None
    # классификация токенов
    grp = pair = None; subj = []; teach = []; aud = []
    roles = []
    for i, t in enumerate(toks):
        if GROUP_RE.match(t): roles.append("group")
        elif PAIR_RE.match(t): roles.append("pair")
        elif PW_RE.match(t): roles.append("pw")
        elif AUD_RE.match(t): roles.append("aud")
        elif INIT_RE.search(t): roles.append("init")
        else: roles.append("txt")
    # находим первый init -> граница subj/teach (фамилия идёт перед инициалом)
    try: i_init = roles.index("init")
    except ValueError: i_init = None
    try: i_aud = roles.index("aud")
    except ValueError: i_aud = None
    teach_start = None
    if i_init is not None:
        teach_start = i_init - 1 if (i_init - 1 >= 0 and roles[i_init - 1] == "txt") else i_init
    for i, (t, r) in enumerate(zip(toks, roles)):
        if r == "group": grp = t.replace(" ", "")
        elif r == "pair": pair = t
        elif r in ("pw",): continue
        elif r == "aud": aud.append(t)
        elif r == "init": teach.append(t)
        else:  # txt -> subj или teach по позиции
            if teach_start is not None and i >= teach_start and (i_aud is None or i < i_aud):
                teach.append(t)
            else:
                subj.append(t)
    if grp: cur_group = grp
    if not cur_group: return cur_group, None
    subj_s = re.sub(r"\s+", " ", " ".join(subj)).strip() or "—"
    teach_s = re.sub(r"\s+", " ", " ".join(teach)).strip()
    aud_s = " ".join(aud) or "—"
    if pair:
        return cur_group, (pair, {"subj": subj_s, "teacher": teach_s, "cab": aud_s})
    # нет номера пары: практика / перенос
    if subj_s != "—" or aud_s != "—":
        return cur_group, ("P", {"subj": subj_s, "teacher": teach_s, "cab": aud_s, "practice": True})
    return cur_group, None

def parse_page(page):
    words = merge_hyphen(page.extract_words(keep_blank_chars=False))
    if not words: return {}
    res = {}; cur = None; last_pr = None
    for row in rows_of(words):
        cur, rec = parse_row(row, cur)
        if not rec: continue
        key, val = rec
        if key == "P":
            # практика или дописывание переноса
            if last_pr and last_pr in res.get(cur, {}):
                res[cur][last_pr]["subj"] = (res[cur][last_pr]["subj"] + " " + val["subj"]).strip()
            else:
                res.setdefault(cur, {}); res[cur]["1"] = val; last_pr = "1"
        else:
            res.setdefault(cur, {}); res[cur][key] = val; last_pr = None
    return res

def main():
    s = sess()
    out = {"updated": datetime.datetime.utcnow().isoformat() + "Z",
           "zvonki": {"125": [["8:00","9:30"],["9:50","11:20"],["11:50","13:20"],["13:30","15:00"],
                              ["15:30","17:00"],["17:10","18:40"],["18:50","20:20"]],
                      "34": [["8:00","9:30"],["9:50","11:20"],["11:50","13:20"],["14:10","15:40"],
                             ["16:00","17:30"],["17:40","19:10"],["19:20","20:50"]]},
           "days": {}}
    for day, url in DAYS.items():
        try:
            r = s.get(url, timeout=45); r.raise_for_status()
            with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                d = {}
                for pg in pdf.pages:
                    for k, v in parse_page(pg).items(): d.setdefault(k, {}).update(v)
                if day == "понедельник" and sum(len(v) for v in d.values()) == 0:
                    print("[DBG] сырые строки extract_text:")
                    print((pdf.pages[0].extract_text() or "")[:2000])
            out["days"][day] = d
            print(f"[OK] {day}: групп={len(d)}")
        except Exception as e:
            print(f"[ERR] {day}: {type(e).__name__}: {e}"); out["days"][day] = {}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Готово →", OUT)

if __name__ == "__main__": main()
