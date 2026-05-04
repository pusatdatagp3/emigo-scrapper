import os
import requests
from bs4 import BeautifulSoup
import time
import sys
from odf.opendocument import OpenDocumentSpreadsheet
from odf.table import Table, TableRow, TableCell
from odf.text import P
from urllib.parse import urljoin

# ====== KONFIGURASI ======
BASE_URL = "https://emigo.gontor.ac.id/mudir/santri/view?kds="

# Optional: isi COOKIES dari browser jika ingin menghindari login programatik
COOKIES = {
    "_csrf-backend": "9b0d2638ea2db1f9663165c4bfee00d420fbd5b94aad586e17c3091892a2b372a%3A2%3A%7Bi%3A0%3Bs%3A13%3A%22_csrf-backend%22%3Bi%3A1%3Bs%3A32%3A%22tWs0ry9ynIR2vjLDUJmth580uQmeJBCr%22%3B%7D",
    "advanced-backend": "2lf5ue5crqipf519shf69f7f4a",
}

# Credentials via environment variables (safer than hardcoding)
EMIGO_USER = os.getenv('EMIGO_USER')
EMIGO_PASS = os.getenv('EMIGO_PASS')

# ====== BACA LIST KDS DARI FILE ======
with open("kds_KMI.txt", "r", encoding="utf-8") as f:
    kds_KMI = [line.strip() for line in f if line.strip()]

# ====== SIAPKAN FILE ODS ======
doc = OpenDocumentSpreadsheet()
table = Table(name="Santri")
doc.spreadsheet.addElement(table)

# header
header = ["KDS", "Stambuk", "Nama", "Nama Arab", "Ayah", "Ayah Arab", "Ibu", "Alamat Lengkap", "Daerah"]
row = TableRow()
for h in header:
    cell = TableCell(valuetype="string")
    cell.addElement(P(text=h))
    row.addElement(cell)
table.addElement(row)

# ====== HELPERS LOGIN/DETECTION ======
LOGIN_CANDIDATES = [
    '/',
    '/site/login',
    '/mudir/site/login',
    '/login',
]

LOGIN_KEYWORDS = ['username', 'password', 'login', 'verify code', 'captcha', 'csrf', 'masuk']


def looks_like_login(soup_or_text):
    text = ''
    if hasattr(soup_or_text, 'get_text'):
        text = soup_or_text.get_text(' ', strip=True)
    else:
        text = str(soup_or_text)
    txt = text.lower()
    return any(kw in txt for kw in LOGIN_KEYWORDS)


def find_login_form(soup):
    # find form containing a password input
    for form in soup.find_all('form'):
        if form.find('input', {'type': 'password'}):
            return form
    return None


def attempt_login(session, base_domain="https://emigo.gontor.ac.id"):
    if not EMIGO_USER or not EMIGO_PASS:
        print("⚠️ Tidak ada kredensial (EMIGO_USER/EMIGO_PASS). Lewati login programatik.")
        return False

    for path in LOGIN_CANDIDATES:
        login_url = urljoin(base_domain, path)
        try:
            r = session.get(login_url, timeout=15)
        except Exception:
            continue
        if r.status_code != 200:
            continue
        soup = BeautifulSoup(r.text, 'html.parser')
        if not looks_like_login(soup):
            continue
        form = find_login_form(soup)
        if not form:
            continue

        action = form.get('action') or login_url
        action_url = urljoin(login_url, action)

        payload = {}
        for inp in form.find_all('input'):
            name = inp.get('name')
            if not name:
                continue
            val = inp.get('value', '')
            itype = inp.get('type', '').lower()
            if itype == 'password':
                payload[name] = EMIGO_PASS
            elif itype in ('text', 'email') or 'user' in name.lower() or 'login' in name.lower() or 'email' in name.lower():
                payload[name] = EMIGO_USER
            else:
                payload[name] = val

        headers = {'Referer': login_url, 'User-Agent': session.headers.get('User-Agent')}
        try:
            post = session.post(action_url, data=payload, headers=headers, timeout=15)
        except Exception as e:
            print(f"⚠️ Gagal submit login ke {action_url}: {e}")
            return False

        # after POST, check if still on login page
        post_soup = BeautifulSoup(post.text, 'html.parser')
        if looks_like_login(post_soup):
            # maybe redirect; try to fetch base page
            try:
                check = session.get(base_domain, timeout=15)
            except Exception:
                return False
            if looks_like_login(check):
                print("⚠️ Login gagal — kredensial mungkin salah atau ada proteksi (captcha).")
                return False
        print(f"✅ Login berhasil (menggunakan {action_url}).")
        return True

    return False


# ====== LOOP DATA ======
# gunakan session agar cookie dan redirect dikelola otomatis
session = requests.Session()
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0 Safari/537.36'}
session.headers.update(headers)
if COOKIES:
    session.cookies.update(COOKIES)

for kds in kds_KMI:
    url = f"{BASE_URL}{kds}"
    print(f"Ambil data {url} ...")

    try:
        r = session.get(url, timeout=15, allow_redirects=True)

        # jika redirect ke login atau status bukan 200 — coba login programatik jika tersedia
        need_login = False
        if r.status_code != 200:
            need_login = True
        else:
            if looks_like_login(BeautifulSoup(r.text, 'html.parser')):
                need_login = True

        if need_login:
            print("⚠️ Terlihat butuh autentikasi atau cookies tidak valid. Mencoba login programatik (jika kredensial tersedia)...")
            ok = attempt_login(session)
            if not ok:
                # jika cookies disediakan, beri tahu user
                if COOKIES and any(COOKIES.values()):
                    print("⚠️ Cookies yang ada mungkin kadaluarsa. Perbarui COOKIES dari browser atau set EMIGO_USER/EMIGO_PASS untuk login programatik.")
                else:
                    print("⚠️ Tidak dapat melanjutkan tanpa autentikasi. Set EMIGO_USER dan EMIGO_PASS atau perbarui COOKIES.")
                # skip atau keluar sesuai kebutuhan
                continue
            # retry request sekali
            r = session.get(url, timeout=15, allow_redirects=True)
            if r.status_code != 200 or looks_like_login(BeautifulSoup(r.text, 'html.parser')):
                print(f"⚠️ Masih terhalang akses setelah login untuk {url} (status {r.status_code}).")
                continue

        # tampilkan info redirect jika ada (debug)
        if r.history and r.url != url:
            print(f"  → Redirected to {r.url} (history {len(r.history)})")

        soup = BeautifulSoup(r.text, "html.parser")

        def ambil(label):
            th = soup.find("th", string=lambda x: x and label in x.strip())
            if not th:
                return ""
            td = th.find_next("td")
            return td.get_text(strip=True) if td else ""

        stambuk   = ambil("Stambuk")
        nama      = ambil("Nama")
        nama_arab = ambil("Nama Arab")
        ayah      = ambil("Ayah")
        ayah_arab = ambil("Ayah Arab")
        ibu       = ambil("Ibu")
        alamat = ambil("Alamat")
        rt     = ambil("Rt")
        rw     = ambil("Rw")
        desa   = ambil("Desa Kelurahan")
        kec    = ambil("Kecamatan")
        kab    = ambil("Kabupaten Kota")
        prov   = ambil("Provinsi")
        kode   = ambil("Kode Pos")
        daerah   = ambil("Daerah")

        alamat_lengkap = ", ".join(
            x for x in [
                alamat,
                f"RT {rt}/RW {rw}" if rt or rw else "",
                desa, kec, kab, prov, kode
            ] if x
        )

        # simpan ke ODS row
        row = TableRow()
        for val in [kds, stambuk, nama, nama_arab, ayah, ayah_arab, ibu, alamat_lengkap, daerah]:
            cell = TableCell(valuetype="string")
            cell.addElement(P(text=val))
            row.addElement(cell)
        table.addElement(row)

        print(f"✅ {kds} | {nama} | {ayah} | {ibu} | {alamat[:30]}...")

    except Exception as e:
        print(f"❌ Error di {url}: {e}")

    time.sleep(1)

# ====== SIMPAN FILE ======
doc.save("For_kmi.ods")
print("Selesai. File tersimpan sebagai For_kmi.ods")