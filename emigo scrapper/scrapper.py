import requests
from bs4 import BeautifulSoup
import csv
import time

# ====== KONFIGURASI ======
BASE_URL = "https://emigo.gontor.ac.id/mudir/santri/view?kds="

# Kalau halaman butuh login, isi cookie dari browser (DevTools -> Application -> Cookies)
COOKIES = {
    "_csrf-backend": "a65397e3197d7746adbcc4604c1519a9002f1fbbeb4ccccb6d9d41d06ca1c5c6a%3A2%3A%7Bi%3A0%3Bs%3A13%3A%22_csrf-backend%22%3Bi%3A1%3Bs%3A32%3A%22M-q_TRuVjo4-wUP3nNwYA9Up5f1dUETd%22%3B%7D",
    "advanced-backend": "fgtc14g8v6jhabnp4hjupm92o0",
    "cf_clearance": "4KiXC3XdQy20muLHsXb36ZvlmCd49XET02dg4y1HgPs-1756449693-1.2.1.1-iazfT5vM5I6qBZlaqofO5RqFwNfjfJlKLfi0OL5om8HbfQgxOkpyXaDvu0gJ43YvpTiW6OpPzqkbqEQMf6Q8FI.8s6zobSGwrUQvGXa9myAgMvcgz8fWCvtXJd7bIn.AX3Os7ybCUH.fzK7.IGH0jOUtUU41O2IrXUN7iFiqE1OAJY3YfQ5337exNDnkh29mDPPrVcv3XriKqtDp1mImgDbLgtqJ597KSlW6hSGDBfw"
}

# ====== BACA LIST KDS DARI FILE ======
with open("kds_list.txt", "r") as f:
    kds_list = [line.strip() for line in f if line.strip()]

# ====== SIMPAN KE CSV ======
with open("hasil_emigo.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["KDS", "Nama Lengkap", "Ayah", "Ibu", "Alamat"])  # header

    for kds in kds_list:
        url = f"{BASE_URL}{kds}"
        print(f"Ambil data {url} ...")

        try:
            r = requests.get(url, cookies=COOKIES, timeout=15)
            if r.status_code != 200:
                print(f"⚠️ Gagal akses {url} (status {r.status_code})")
                continue

            soup = BeautifulSoup(r.text, "html.parser")

            # Ambil data dari tabel
            def ambil(label):
                th = soup.find("th", string=label)
                return th.find_next("td").get_text(strip=True) if th else ""

            nama_lengkap   = ambil("Nama")
            ayah   = ambil("Ayah")
            ibu    = ambil("Ibu")
            alamat = ambil("Alamat")

            writer.writerow([kds, nama_lengkap, ayah, ibu, alamat])
            print(f"✅ {kds} | Ayah: {ayah} | Ibu: {ibu} | Alamat: {alamat[:30]}...")

        except Exception as e:
            print(f"❌ Error di {url}: {e}")

        time.sleep(1)  # delay biar server tidak kaget
print("Selesai.")