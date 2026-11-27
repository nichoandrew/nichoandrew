# Setup

Semua yang perlu kamu ubah ada di **`scripts/config.json`**. Tidak ada script yang
hardcode nama, username, atau warna.

## 1. Isi config

```json
{
  "username": "USERNAME_GITHUB_KAMU",
  "name": "Nama Kamu",
  "prompt": "kamu@github",          // yang muncul di judul tiap section
  "role": "Fullstack Developer",
  "now": "Building AI products at Company",
  "prev": "Founding Engineer at Startup",
  "stack": "TypeScript · React · Node · Python",
  "highlights": "10 products shipped · 3 OSS repos",
  "contact": "kamu@example.com",
  "timezone": "Asia/Jakarta (UTC+07:00)"
}
```

`username` **wajib** diisi — dipakai untuk scraping contribution graph.

## 2. Buat repo "magic"

README hanya tampil di profil kalau nama repo-nya **persis sama dengan username**
GitHub kamu.

```bash
gh repo create USERNAME --public --clone
```

Atau lewat web: repo baru dengan nama = username kamu, centang *Add a README file*,
lalu copy semua file dari folder ini ke repo itu.

## 3. Install

**PowerShell (Windows)**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r scripts/requirements-portrait.txt
```

**bash / zsh**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r scripts/requirements-portrait.txt
```

Dua file requirement sengaja dipisah:
`requirements.txt` (requests + bs4) cuma untuk workflow harian — ringan.
`requirements-portrait.txt` (rembg, opencv, numpy, pillow) cuma untuk bikin potret,
dijalankan sekali per foto.

## 4. Generate artefak

```bash
# potret: pakai foto, atau tanpa foto untuk placeholder
python scripts/prep_photo.py foto-kamu.jpg
python scripts/make_ascii_svg.py
# tanpa foto sama sekali (placeholder inisial + gradient)
python scripts/make_ascii_svg.py --demo

# info card
python scripts/make_info_card.py

# heatmap (butuh internet)
python scripts/fetch_contributions.py
python scripts/render_heatmap_svg.py

# README.md + preview.html, dari config (jalankan setiap kali config berubah)
python scripts/render_readme.py
```

`prompt` di `README.md` dan `preview.html` **tidak diedit manual** — keduanya
di-generate, jadi kalau kamu ganti `prompt` di config cukup jalankan ulang
`render_readme.py`. Output: `portrait.svg`, `info-card.svg`, `contrib-heatmap.svg`
di root repo.

**Soal format foto:** input-nya bebas — `jpg`, `png`, `webp`, apa pun yang bisa
dibaca Pillow. **Tidak perlu SVG.** Yang berformat `.svg` adalah *output*-nya,
karena GitHub membuang `<script>` dan inline CSS dari README tetapi tetap
menjalankan animasi di dalam SVG.

**Pipeline potret** (`prep_photo.py`), karena grid 100 kolom itu resolusinya brutal:

1. **Deteksi wajah** (Haar cascade bawaan OpenCV) lalu crop ketat ke kepala + bahu.
   Tanpa ini wajah cuma jadi beberapa karakter dan hilang di antara rambut.
2. **Hapus background** — pakai `rembg` kalau terinstall, kalau tidak fallback ke
   GrabCut yang di-seed kotak wajah (bukan kotak tengah buta).
3. **Composite ke putih** supaya background jadi karakter spasi.
4. **CLAHE** untuk mengembalikan highlight & shadow lokal.

`rembg` **opsional tapi sangat disarankan** — modelnya jauh lebih akurat pada foto
berlampu dramatis. Install sekali: `pip install rembg`. Run pertama mengunduh
model ±176 MB.

## 5. Cek hasilnya

Buka **`preview.html`** langsung di browser (double-click). File itu meniru tampilan
profil GitHub: heatmap 860px, portrait 370px, card 490px, di atas background gelap.
Animasi SVG jalan di situ sama seperti di GitHub.

`preview.html` ada di `.gitignore`, jadi tidak ikut ter-commit.

Kalau di preview animasi jalan tapi di GitHub tidak, biasanya SVG-nya ter-commit
dalam keadaan salah. Cek isinya:

```bash
git show HEAD:portrait.svg | head -c 200
```

Harus mulai dengan `<svg xmlns=...`. Kalau yang keluar pesan error atau HTML
404, file-nya belum pernah di-generate.

## 6. Push

```bash
git init -b main
git add .
git commit -m "feat: animated profile readme"
git remote add origin https://github.com/USERNAME/USERNAME.git
git push -u origin main
```

## 7. Aktifkan workflow

Workflow di `.github/workflows/update-profile-art.yml` otomatis jalan
06:17 UTC tiap hari. Cek sekali manual: tab **Actions** → *Update profile art* →
**Run workflow**.

Yang perlu diperhatikan:

- **`permissions: contents: write`** wajib. Default `GITHUB_TOKEN` read-only, dan
  tanpa ini commit balik akan gagal.
- **`settings > Actions > General > Workflow permissions`** harus mengizinkan
  read & write, kalau tidak `git-auto-commit-action` error 403.
- Cron GitHub **dimatikan setelah 60 hari repo tanpa aktivitas**. Di sini aman
  karena commit harian itu sendiri yang menjaga repo aktif — tapi kalau workflow
  gagal berhari-hari, trigger bisa mati. Cek tab Actions seminggu sekali.
- Kalau parser heatmap pecah karena GitHub ganti markup, script akan **gagal
  dengan pesan jelas** (bukan diam-diam menulis data kosong), dan commit tidak
  terjadi sehingga SVG lama tetap tampil.

## Yang perlu diedit manual

| File | Apa |
|---|---|
| `scripts/config.json` | identitas + warna |
| `README.md` | ganti `dev@github` → `prompt` di config, dan link LinkedIn/GitHub/email di bagian bawah |

## Kustomisasi cepat

**Ganti warna aksen** di `config.json` → `colors.accent` (kursor ASCII & baris role).

**Ubah resolusi potret** → `ascii.cols` (default 100). Naikkan ke 120–140 kalau
fotonya detail; turunkan ke 80 kalau terlalu ramai.

**Ubah karakter ASCII** → `ascii.ramp`. Urutan dari terang ke gelap, karakter
pertama sebaiknya spasi:

```
" .`:-=+*cs#%@"     halus
" .:-=+*#%@"        lebih kontras, lebih sedikit nada
" .'`^\",:;Il!i~"   klasik, lebih berisik
```

**Palet heatmap** → `colors.palette` (array 6 warna, index 0 = hari kosong).

**Snake di atas heatmap** → blok `snake`:

```json
"snake": {
  "enabled": true,
  "segments": 8,      // panjang badan (termasuk kepala)
  "step_ms": 32,      // ms per sel; kecil = cepat
  "loops": 1,         // 1 = sekali lalu hilang, 0 = looping terus
  "color": "#58a6ff"  // opsional; default colors.key (biru, bukan hijau)
}
```

Snake menempuh seluruh grid sekali (±12 detik pada 370 sel), lalu memudar.
Warnanya sengaja biru, bukan hijau: kalau hijau, badan ular tidak bisa dibedakan
dari sel kontribusi dan heatmap jadi menyesatkan. Setel `enabled: false` untuk
mematikannya.
