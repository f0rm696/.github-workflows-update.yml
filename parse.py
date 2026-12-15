import io, json, re, datetime
import requests
import pdfplumber

PDF_URL = "https://21chkt.ru/raspisanie.pdf"
OUT = "raspisanie.json"

def download_pdf():
    r = requests.get(PDF_URL, timeout=60)
    r.raise_for_status()
    return r.content

def parse_pdf(data):
    result = {}
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            dates = re.findall(r"(\d{2}\.\d{2}(?:\.\d{4})?)", text)
            if not dates:
                continue
            date = dates[-1]
            if len(date) == 5:
                date += "." + str(datetime.date.today().year)

            groups = re.findall(r"([А-ЯA-Z]{1,3}-\d{1,3})", text)
            groups = sorted(set(groups))
            result.setdefault(date, {})

            lines = [l.strip() for l in text.split("\n") if l.strip()]
            for group in groups:
                result[date].setdefault(group, {})
                pair_num = 0
                for line in lines:
                    m = re.match(r"^([1-6])[\.\)]\s*(.+)", line)
                    if m:
                        pair_num = int(m.group(1))
                        body = m.group(2)
                    elif pair_num and group in line:
                        body = line
                    else:
                        continue

                    if group in body:
                        cab = re.search(r"(\d+[А-Яа-яA-Za-z]?|\d+\.\d+)", body)
                        subj = body.split(group)[-1].strip()
                        if cab:
                            subj = subj.replace(cab.group(1), "").strip(" -—.,")
                            result[date][group][str(pair_num)] = {
                                "предмет": subj or "—",
                                "кабинет": cab.group(1),
                                "время": ""
                            }
                        else:
                            result[date][group][str(pair_num)] = {
                                "предмет": subj or "—",
                                "кабинет": "—",
                                "время": ""
                            }
    return result

def main():
    print("Скачиваю PDF...")
    data = download_pdf()
    print(f"Получено {len(data)} байт")
    rasp = parse_pdf(data)
    print(f"Дней: {len(rasp)}")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(rasp, f, ensure_ascii=False, indent=2)
    print("Готово →", OUT)

if __name__ == "__main__":
    main()
