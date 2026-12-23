# Pixa — Voice-to-Prompt Desktop Companion

![Windows](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Backend-FastAPI%20%2B%20faster--whisper-3776AB?logo=python&logoColor=white)
![React](https://img.shields.io/badge/Frontend-React%20%2B%20TypeScript-61DAFB?logo=react&logoColor=black)
![Tauri](https://img.shields.io/badge/Rust%20Shell-Tauri%20v2%20Ready-FFC131?logo=tauri&logoColor=black)

**Pixa** adalah aplikasi *side-notch* desktop Windows yang ringan, estetis, dan *frameless* untuk mengubah dikte suara (bahasa Indonesia campur istilah *coding* Inggris) atau teks mentah menjadi prompt teknis yang rapi dan selaras dengan konteks sesi **Antigravity CLI**.

---

## Fitur Utama

- **Side-Notch Frameless & Proximity Hover:** Menempel mulus di tepi **Kiri** atau **Kanan** monitor dengan sudut cekung (*concave fillets*), otomatis membuka saat kursor mendekat dan menutup saat menjauh (atau kunci dengan mode **Pin**).
- **Kustomisasi Posisi Multi-Monitor:** Pilih **Monitor 1 / Monitor 2**, sisi layar (**Kiri / Kanan**), dan atur **posisi vertikal (`5%`–`95%`)** langsung dari menu **Pengaturan**.
- **3 Maskot 3D & 6 Ekspresi Hidup:** Pilih karakter **Api**, **Kucing**, atau **Chibi**, kustomisasi warna (6 preset + *custom color picker*), 3 bentuk mata (**Kapsul**, **Bulat**, **Sipit**), serta 6 ekspresi (**Kedip**, **Sipit**, **Melirik**, **Dengar**, **Tidur** otomatis saat idle, dan **Kaget**).
- **Tema & Gaya Permukaan:** Mendukung **Terang / Gelap** (*pitch-black* ala Dynamic Island) serta gaya permukaan **Default** dan **Liquid Glass** (kaca *frosted* berlapis highlight specular).
- **Push-to-Talk & STT Lokal Gratis:** Rekam suara lokal dengan **`faster-whisper`** (`large-v3-turbo` / `small`), otomatis menggunakan GPU NVIDIA (CUDA) dengan fallback aman ke CPU (`INT8`).
- **Incremental Context Summary (Tanpa RAG):** Membaca file `transcript.jsonl` Antigravity CLI secara inkremental (0 token jika tidak ada pesan baru; hanya memproses *delta* pesan baru) dan menyertakan 1–2 pesan mentah terakhir agar detail teknis tetap akurat.
- **One-Click Refine & Copy:** 3 gaya output (**Singkat**, **Detail**, **Bug**), pintasan global **`Ctrl+Shift+Space`**, tombol **Rapikan / Voice / Salin** dalam *floating glass pill*, serta **Riwayat Perintah**.

---

## Arsitektur

| Lapisan | Teknologi | Folder |
| :--- | :--- | :--- |
| **Desktop Shell (aktif)** | Python `pywebview` (Edge WebView2) + DWM Glass + `pystray` + `pynput` | `launcher/` |
| **Desktop Shell (Tauri v2)** | Rust + Tauri v2 + `notify` + `tauri-plugin-global-shortcut` | `src-tauri/` |
| **Frontend UI** | React 18 + TypeScript + Vite | `frontend/` |
| **Backend & AI** | FastAPI + SQLite (WAL) + `watchdog` + `sounddevice` + `faster-whisper` + `agy.exe` | `backend/` |

> **Catatan resource:** `faster-whisper` bersifat *lazy-load* — jika hanya memakai fitur **Rapikan / Refine Prompt**, aplikasi hanya memakai ~50–90 MB RAM dan **0 MB VRAM**.

---

## Instalasi & Menjalankan (Windows)

### Prasyarat
- Windows 10 / 11 (WebView2 Runtime bawaan)
- Python 3.12+ & [`uv`](https://docs.astral.sh/uv/)
- Node.js 20+
- Antigravity CLI (`agy`) terpasang & sudah login
- *(Opsional, untuk STT GPU cepat)* GPU NVIDIA + CUDA (`nvidia-cublas-cu12`, `nvidia-cudnn-cu12`)

### 1. Clone & Setup Backend
```powershell
git clone https://github.com/Miko-Ard/Pixa.git
cd Pixa

uv venv backend\.venv --python 3.12
uv pip install --python backend\.venv\Scripts\python.exe -r backend\requirements.txt
```

### 2. Build Frontend
```powershell
cd frontend
npm install
npm run build
cd ..
```

### 3. Jalankan Pixa
```powershell
.\scripts\start_pixa.ps1
```

Mode development (FastAPI `--reload` + Vite dev server):
```powershell
.\scripts\dev.ps1
```

---

## Build `.exe`

**Menggunakan PyInstaller (tanpa MSVC Build Tools):**
```powershell
.\launcher\build_exe.ps1
# Output: dist\Pixa\Pixa.exe
```

**Menggunakan Tauri v2 (Rust — membutuhkan Visual Studio C++ Build Tools & Windows SDK):**
```powershell
cd src-tauri
cargo tauri build
```

---

## Lisensi

Proyek personal oleh [@Miko-Ard](https://github.com/Miko-Ard).
