<p align="center">
  <img src="docs/assets/pixa-hero.jpg" alt="Pixa — Voice-to-Prompt Side-Notch for Windows" width="100%" />
</p>

<h1 align="center">Pixa — Voice-to-Prompt Desktop Companion</h1>

<p align="center">
  <a href="https://github.com/Miko-Ard/Pixa/releases/latest">
    <img src="https://img.shields.io/badge/Download-pixa.exe%20(v0.2.0)-FF4FA3?style=for-the-badge&logo=windows&logoColor=white" alt="Download pixa.exe" />
  </a>
  <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?style=for-the-badge&logo=windows&logoColor=white" alt="Windows" />
  <img src="https://img.shields.io/badge/Shell-Rust%20%2B%20Tauri%20v2%20(~9%20MB)-FFC131?style=for-the-badge&logo=tauri&logoColor=black" alt="Tauri v2" />
  <img src="https://img.shields.io/badge/STT-faster--whisper%20Offline-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="faster-whisper" />
</p>

**Pixa** adalah aplikasi *side-notch* desktop Windows yang sangat ringan (~9 MB dengan **Rust + Tauri v2**), *frameless*, dan bebas *flicker* untuk mengubah dikte suara (Bahasa Indonesia campur istilah *coding* Inggris) atau teks mentah menjadi prompt teknis yang rapi dan selaras dengan konteks sesi **Antigravity CLI**.

---

## Unduh Langsung (`pixa.exe`)

Ingin langsung mencoba tanpa compile manual?

1. Buka halaman **[Releases terbaru](https://github.com/Miko-Ard/Pixa/releases/latest)**
2. Unduh **`pixa.exe`** (~9.2 MB)
3. Jalankan `pixa.exe` — aplikasi otomatis mulai tertutup (*collapsed*) di tepi kanan layar dengan **Dark Mode** default
4. Pada pemakaian pertama, **tutorial interaktif** akan memandu kamu menyiapkan model suara offline (`faster-whisper`) langsung di dalam aplikasi lengkap dengan *blur overlay* & *progress bar*

> **Catatan:** Untuk fitur suara & *refine*, pastikan backend Python (`backend/.venv`) dan Antigravity CLI (`agy`) tersedia di komputer jika menjalankan dari repository ini.

---

## Fitur Utama

<p align="center">
  <img src="docs/assets/pixa-voice.jpg" alt="Speak Naturally. Prompt Ready." width="100%" />
</p>

- **Transkripsi Lokal Offline (`faster-whisper`):** Mendukung dikte Bahasa Indonesia + Inggris campur menggunakan **`large-v3-turbo`** (paling akurat) atau **`small`** (lebih ringan). Otomatis memakai GPU NVIDIA (CUDA) dengan fallback aman ke CPU (`INT8`).
- **Onboarding & Unduhan Model In-App:** Tutorial 4 langkah (**Next / Skip**) untuk pengguna baru, deteksi cache model otomatis, serta layar unduh ber-*blur* dengan **progress bar real-time** yang langsung mengaktifkan model begitu selesai.
- **Incremental Context Summary (Tanpa RAG):** Membaca `transcript.jsonl` Antigravity CLI secara inkremental (0 token jika tidak ada pesan baru; hanya memproses *delta* pesan baru).
- **One-Click Refine & Copy:** 3 gaya output (**Singkat**, **Detail**, **Bug**), pintasan global **`Ctrl+Shift+Space`**, tombol **Rapikan / Voice / Salin**, dan **Riwayat Perintah**.

<p align="center">
  <img src="docs/assets/pixa-mascots.jpg" alt="Liquid Glass & Custom Mascots" width="100%" />
</p>

- **Side-Notch Smooth & Click-Through (Rust Tauri v2):** Window *fixed-size* transparan tanpa resize OS sehingga animasi expand/collapse mulus tanpa *flicker* dan 100% tembus klik saat tertutup.
- **3 Maskot 3D & 7 Warna Vinyl:** Pilih karakter **Api**, **Kucing**, atau **Chibi 3D** dengan 7 warna preset (**Obsidian Black**, **Coral**, **Pixa Pink**, **Sky**, **Periwinkle**, **Mint**, **Midnight**) + *custom color picker* OKLCH real-time, 3 bentuk mata (**Kapsul**, **Bulat**, **Sipit**), dan 6 ekspresi hidup (**Kedip**, **Sipit**, **Melirik**, **Dengar**, **Tidur**, **Kaget**).
- **Dark Mode Default & Liquid Glass:** Tampilan *pitch-black* (`#050507`) secara default, mendukung **Terang / Gelap**, gaya permukaan **Default** atau **Liquid Glass**, serta pengaturan **Monitor**, sisi (**Kiri / Kanan**), dan posisi vertikal (**5%–95%**).

---

## Arsitektur

| Lapisan | Teknologi | Folder |
| :--- | :--- | :--- |
| **Desktop Shell (Rilis / Ringan)** | Rust + Tauri v2 + `notify` + `tauri-plugin-global-shortcut` | `src-tauri/` |
| **Desktop Shell (Alternatif Python)** | `pywebview` (Edge WebView2) + DWM Glass + `pystray` + `pynput` | `launcher/` |
| **Frontend UI** | React 18 + TypeScript + Vite | `frontend/` |
| **Backend & AI** | FastAPI + SQLite (WAL) + `watchdog` + `sounddevice` + `faster-whisper` + `agy.exe` | `backend/` |

---

## Menjalankan dari Source (Windows)

### Prasyarat
- Windows 10 / 11 (WebView2 Runtime bawaan)
- Python 3.12+ & [`uv`](https://docs.astral.sh/uv/)
- Node.js 20+
- Rust & MSVC Build Tools *(untuk compile Tauri v2)*
- Antigravity CLI (`agy`) terpasang & sudah login

### Setup Backend & Frontend
```powershell
git clone https://github.com/Miko-Ard/Pixa.git
cd Pixa

uv venv backend\.venv --python 3.12
uv pip install --python backend\.venv\Scripts\python.exe -r backend\requirements.txt

cd frontend
npm install
npm run build
cd ..
```

### Build `pixa.exe` (Rust / Tauri v2)
```powershell
cd src-tauri
cargo build --release --features tauri/custom-protocol
# Output: src-tauri\target\release\pixa.exe (~9.2 MB)
```

### Mode Development (Python Shell)
```powershell
.\scripts\start_pixa.ps1
```

---

## Lisensi

Proyek personal oleh [@Miko-Ard](https://github.com/Miko-Ard).
