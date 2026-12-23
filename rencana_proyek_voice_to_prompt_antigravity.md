# Project Plan: Voice-to-Prompt Formatter (Antigravity CLI Integrated)

## 1. Latar Belakang & Masalah

Saat melakukan *prompting* ke AI coding agent (**Antigravity CLI**), mengetik instruksi panjang terasa melelahkan. Penggunaan *voice-to-text* bawaan di platform web (seperti Claude/ChatGPT/Gemini) sering menimbulkan masalah:

* **Delay & Auto-koreksi Agresif:** Fitur *streaming auto-correct* saat masih berbicara sering mengubah kata (terutama bahasa Indonesia campur istilah *coding* bahasa Inggris) dan menimbulkan *delay*.
* **Konteks Tidak Sinkron:** Jika transkrip suara dikirim ke *prompt enhancer* biasa, hasilnya sering melenceng atau membuat AI agent bingung karena *enhancer* tidak tahu riwayat obrolan dan progres proyek terakhir.
* **Boros RAM & Mengganggu Fokus:** Membuka tab browser khusus hanya untuk dikte suara memakan RAM tambahan dan memecah fokus dari terminal/IDE.

## 2. Solusi & Konsep Utama

Membangun **aplikasi desktop Windows (`.exe`)** yang ringan (bukan tab web), berjalan di *floating window* / *system tray* dengan alur kerja layaknya asisten pribadi:

1. **Integrasi Folder Resume Antigravity CLI (Hybrid):** Default otomatis memilih sesi/resume terbaru yang aktif, dilengkapi **dropdown sesi** untuk pindah proyek secara manual.
2. **Incremental Context Summary (Tanpa RAG):**
   * Membaca seluruh isi *resume* **hanya 1 kali di awal** saat sesi pertama dipilih untuk membuat **Context Snapshot** (buku catatan proyek).
   * Memantau perubahan file *resume* secara otomatis di *background* (*file watcher*). Saat ada chat baru dari kamu/AI agent, aplikasi **hanya membaca pesan baru** (*delta*) untuk memperbarui *snapshot*—hemat kuota dan selalu *up-to-date*.
   * Menyertakan **1–2 pesan mentah terakhir** saat proses *refine* agar detail teknis spesifik (nama fungsi, baris kode, pesan *error*) tidak hilang akibat peringkasan.
3. **Push-to-Talk & STT Lokal Gratis (`faster-whisper`):** Rekam suara sampai selesai tanpa *live auto-correct*, lalu proses transkripsi secara lokal di PC sendiri.
4. **AI Prompt Formatter (Antigravity Auth & Model Dropdown):** Menggunakan *auth* lokal bawaan Antigravity untuk mengambil daftar model, menampilkannya di **dropdown**, lalu merapikan transkrip suara agar selaras dengan konteks proyek.
5. **One-Click Copy:** Menampilkan hasil prompt yang sudah rapi (bisa diedit manual sedikit jika perlu) dengan tombol **Copy** untuk langsung ditempel ke Antigravity CLI.

## 3. Alur Kerja (Workflow) Sehari-hari

1. **Buka Aplikasi (di Floating Window / System Tray):**
   * Pilih **Sesi / Resume Antigravity CLI** (otomatis terisi yang paling baru) — indikator status menampilkan *"Synced"* atau *"Updating X new msgs..."*.
   * Pilih **Model AI Formatter** dari dropdown (diambil otomatis via *auth* Antigravity).
2. **Rekam Suara (*Push-to-Talk*):**
   * Tekan tombol **Record** (atau *global hotkey*) → bicara bebas bahasa Indonesia campur istilah *coding* Inggris → tekan **Stop**.
3. **Transkripsi Lokal (`faster-whisper`):**
   * Audio langsung diubah menjadi teks mentah tanpa *delay* akibat *auto-correct* di tengah kalimat.
4. **Refine / Format Prompt:**
   * Aplikasi menggabungkan: `[System Prompt] + [Context Snapshot] + [1–2 Pesan Mentah Terakhir] + [Transkrip Suara]` lalu mengirimnya ke model AI pilihanmu.
5. **Review & Copy:**
   * Hasil prompt yang rapi, jelas, dan nyambung dengan konteks muncul di kotak teks. Klik **Copy** lalu *paste* ke Antigravity CLI.

## 4. Arsitektur & Komponen Utama

### A. Input Audio & Speech-to-Text (`faster-whisper` Lokal)
* **Metode:** *Push-to-Talk* (simpan audio sementara, transkripsi setelah *Stop*).
* **Engine Utama:** **`faster-whisper`** (berbasis CTranslate2, kuantisasi INT8/FP16) — 100% gratis, *private*, stabil di Windows, dan mudah dibungkus ke aplikasi desktop.
* **Pilihan Model di Settings:**
  * `large-v3-turbo`: Akurasi terbaik untuk bahasa Indonesia campur istilah teknis Inggris (direkomendasikan jika ada GPU NVIDIA / RAM lega).
  * `small`: Lebih ringan dan cepat untuk dijalankan murni di CPU laptop.
* **Vocabulary Hint (Opsional):** Menyisipkan nama file/istilah teknis utama dari *Context Snapshot* ke parameter `initial_prompt` milik `faster-whisper` agar istilah *coding* tidak salah dengar.

### B. Pemantau Resume Antigravity CLI & Incremental Summary
* **Tanpa RAG:** Karena riwayat chat bersifat kronologis (bukan ribuan dokumen acak), metode *Incremental Summary* jauh lebih akurat, ringan, dan tanpa perlu *vector database* atau *embedding model*.
* **File Watcher (Rust):** Menggunakan crate `notify` untuk memantau folder penyimpanan file sesi/*resume* Antigravity CLI secara *real-time*.
* **Struktur Cache Lokal (SQLite / JSON):**
  * `session_id`: ID unik sesi/resume Antigravity CLI.
  * `file_path`: Lokasi file *resume* lokal.
  * `last_synced_msg_id`: Penanda pesan terakhir yang sudah masuk ke ringkasan.
  * `context_summary`: Teks ringkasan terstruktur (*Context Snapshot* berisi tujuan proyek, *tech stack*, file utama, progres, dan tugas terakhir).
  * `updated_at`: Timestamp pembaruan terakhir.
* **Logika Sync:**
  * **Jika belum ada di cache:** Baca seluruh isi *resume* 1 kali → generate *Context Snapshot* → simpan `last_synced_msg_id`.
  * **Jika sudah ada & file berubah:** Baca hanya pesan baru setelah `last_synced_msg_id` → kirim `[Context Snapshot lama] + [Pesan baru]` ke AI untuk update → simpan kembali.
  * **Jika tidak ada pesan baru:** Langsung pakai cache (0 token terbuang untuk membaca ulang riwayat).

### C. AI Model Formatter & Antigravity Auth
* **Autentikasi:** Menggunakan kredensial/sesi *auth* lokal yang sama dengan Antigravity sehingga tidak perlu memasukkan API key manual.
* **Dynamic Model Dropdown:** Mengambil daftar model yang tersedia melalui *auth* Antigravity saat aplikasi dibuka.
* **Aturan System Prompt (Ketat):**
  * Berfungsi murni sebagai **editor & formatter**, bukan perancang ulang.
  * Merapikan bahasa lisan (Indonesia-Inggris campur) menjadi prompt teknis yang terstruktur dan jelas.
  * Menyelaraskan istilah teknis dengan *Context Snapshot* dan 1–2 pesan mentah terakhir.
  * **Dilarang** mengarang fitur baru atau mengubah maksud asli pengguna.

### D. Antarmuka Pengguna (Desktop UI Minimalis)
* **Header / Bar Kontrol:**
  * Dropdown **Sesi Resume Antigravity CLI** + badge status (*Synced / Updating*).
  * Dropdown **Model AI Formatter**.
* **Panel Rekam:** Tombol **Record / Stop** dengan indikator durasi dan animasi gelombang sederhana.
* **Kotak Transkrip Mentah:** Menampilkan hasil `faster-whisper` (dapat dikoreksi cepat jika ada kata salah dengar).
* **Tombol "Refine Prompt":** (Opsional: bisa diatur *auto-refine* langsung setelah *Stop*).
* **Kotak Hasil Prompt + Tombol Copy:** Area teks *editable* dengan notifikasi *"Copied!"*.

## 5. Tech Stack & Estimasi Resource (Target `.exe`)

### Tech Stack
* **Desktop Shell & Core Backend:** **Tauri (Rust)** — ukuran installer kecil (~5–15 MB), UI modern (WebView2 bawaan Windows dengan HTML/Tailwind/JS atau React), menangani *window*, *system tray*, *global shortcut*, *file watcher* (`notify`), dan cache SQLite/JSON lokal.
* **AI & STT Sidecar:** **Python (FastAPI lokal)** — menjalankan **`faster-whisper`**, parsing file *resume* Antigravity CLI jika perlu, serta mengelola *auth* & *request* ke model formatter.
  *(Catatan: Untuk versi masa depan, seluruh logika Python bisa dimigrasikan ke Full Rust menggunakan `whisper-rs` jika ingin tanpa sidecar sama sekali.)*

### Estimasi Penggunaan RAM & CPU
* **Kondisi Idle / Standby (di System Tray):**
  * RAM: **~50 – 90 MB** (jauh lebih ringan dibanding membuka 1 tab browser Chrome/Claude ~200–400 MB).
  * CPU: **~0 – 1%**.
* **Saat Proses Transkripsi (`faster-whisper` aktif 1–3 detik):**
  * Model `small` (CPU/INT8): tambahan **~300 – 600 MB RAM**.
  * Model `large-v3-turbo` (GPU/CPU): tambahan **~1 – 2 GB RAM/VRAM**.

## 6. Tahapan Pengembangan (Roadmap)

### Fase 1: Koneksi Antigravity CLI & Auth Model
* [ ] Identifikasi lokasi folder & format file *resume* Antigravity CLI di lokal.
* [ ] Implementasi *auth reader* Antigravity untuk *fetch* daftar model yang tersedia (`GET /models`).
* [ ] Buat modul pendeteksi daftar sesi & pembaca pesan dari file *resume* (`GET /sessions`, `GET /sessions/{id}/messages`).

### Fase 2: Sistem Cache & Incremental Summary
* [ ] Buat database/file cache lokal untuk menyimpan `session_id`, `last_synced_msg_id`, dan `context_summary`.
* [ ] Pasang logika *init summary* (baca 1x di awal) dan *delta update* (hanya kirim pesan baru).
* [ ] Tambahkan *file watcher* (crate `notify` di Rust) untuk mendeteksi perubahan file *resume* secara otomatis.

### Fase 3: Integrasi `faster-whisper` (Lokal STT)
* [ ] Setup `faster-whisper` dengan deteksi otomatis GPU (CUDA) atau *fallback* ke CPU (INT8).
* [ ] Buat endpoint `POST /transcribe` untuk menerima rekaman audio *push-to-talk* dan mengembalikan teks mentah.
* [ ] Uji akurasi bahasa Indonesia campur istilah teknis Inggris (`small` vs `large-v3-turbo`).

### Fase 4: AI Formatter Pipeline
* [ ] Buat endpoint `POST /refine` yang menggabungkan `model_id`, `context_summary`, `last_2_messages`, dan `transkrip_mentah`.
* [ ] Susun dan uji *system prompt* ketat agar hasil prompt rapi, akurat, dan tidak mengarang fitur baru.

### Fase 5: Desktop UI (Tauri + Rust) & Build `.exe`
* [ ] Bangun UI *floating window* minimalis (Dropdown Sesi, Dropdown Model, Record, Transkrip, Refine, Copy).
* [ ] Integrasikan UI Tauri (Rust) dengan *sidecar* Python lokal.
* [ ] Tambahkan *global hotkey* untuk *push-to-talk* cepat dan *build* installer `.exe` untuk Windows.

### Fase 6: Improvement Lanjutan (Opsional)
* [ ] Tambah pilihan gaya prompt (*Singkat / Teknis Detail / Bug Report*).
* [ ] Tambah opsi *engine* STT alternatif (misal `Qwen3-ASR`) di menu Settings.
* [ ] Tambah fitur riwayat prompt yang pernah dibuat.