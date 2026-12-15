import fs from "fs";
import pdf from "pdf-parse/lib/pdf-parse.js";

// Прямая ссылка на PDF с расписанием
const PDF_URL = "https://21chkt.ru/sites/default/files/files/Zamena/1_ponedelnik.pdf";
const JSON_FILE = "raspisanie.json";

// Жёсткий таймаут 10 секунд — если сайт тупит, сразу падаем в кэш
const TIMEOUT_MS = 10000;

async function main() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);

  try {
    const res = await fetch(PDF_URL, {
      signal: controller.signal,
      headers: { "User-Agent": "Mozilla/5.0" }
    });
    clearTimeout(timer);

    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    const buffer = Buffer.from(await res.arrayBuffer());
    const data = await pdf(buffer);

    const json = {
      last_updated: new Date().toISOString(),
      content: data.text,
      status: "success"
    };

    fs.writeFileSync(JSON_FILE, JSON.stringify(json, null, 2), "utf8");
    console.log("✅ Расписание обновлено.");
  } catch (e) {
    clearTimeout(timer);
    console.error("⚠️ Ошибка:", e.message);

    // Фоллбек на кэш, чтобы виджет не сломался
    if (fs.existsSync(JSON_FILE)) {
      const old = JSON.parse(fs.readFileSync(JSON_FILE, "utf8"));
      old.last_updated = new Date().toISOString() + " (кэш)";
      old.status = "cached";
      fs.writeFileSync(JSON_FILE, JSON.stringify(old, null, 2), "utf8");
      console.log("🔄 Использован кэш.");
    } else {
      process.exit(1);
    }
  }
}

main();

