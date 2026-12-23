# PLAN_UI.md — Spesifikasi Desain UI **Pixa** (Exact Figma Blueprint)

Dokumen ini adalah acuan utama (single source of truth) untuk membangun UI **Pixa** sesuai desain Figma dan preferensi interaksi yang diminta. Prinsip utamanya adalah: **pure bersih, simpel, padat, estetis, dan frameless**.

---

## 1. Bentuk Luar & Mekanisme Side-Notch

- **Posisi:** Menempel (*docked*) di **tepi kanan layar** desktop Windows, tanpa bingkai jendela (tanpa tombol close `×`, minimize `_`, maupun maximize `□`).
- **Bentuk:** *Side-notch* ala iPhone/Dynamic Island dengan **sudut cekung (*concave fillets*) di sisi atas-kanan dan bawah-kanan** sehingga tampak menyatu secara mulus dengan tepi layar.
- **Perilaku Buka/Tutup (Proximity Hover):**
  - Saat **tertutup (*collapsed*)**, hanya terlihat tab kecil di sisi kanan yang menampilkan maskot api **Pixa**.
  - Saat **kursor mendekat (*proximity hover*)**, panel memanjang halus ke kiri (*spring transition*).
  - Saat **kursor menjauh**, panel otomatis menutup kembali setelah jeda singkat (~450ms), **kecuali** mode **Pin** aktif atau pengguna sedang mengetik / merekam suara.

---

## 2. Struktur Layar Utama (Pure Bersih — 3 Bagian Saja)

Layar utama **TIDAK** memiliki deretan tombol di header atas. Seluruh tampilan utama hanya terdiri dari **3 blok vertikal**:

```text
╭────────────────────────────────────────╮
│  ╭──────────────────────────╮   ⚙️     │  ← 1. Hero Card (Gradient Acak)
│  │  [Maskot]  Current Context          │       + Sudut kanan atas "kemakan"
│  │            BACKEND API PIXA BLABLA  │         untuk ikon Settings (⚙️)
│  │            Gemini 4 Neon            │
│  │                          [Singkat▾] │  ← Dropdown gaya di kanan bawah kartu
│  ╰──────────────────────────╯          │
│                                        │
│  Teks Perintah :                       │  ← 2. Area Teks Perintah
│  ╭──────────────────────────────────╮  │
│  │                                  │  │
│  │   (Hasil suara / ketikan rapi)   │  │
│  │                                  │  │
│  ╰──────────────────────────────────╯  │
│                                        │
│        ╭────────────────────╮          │  ← 3. Floating Bottom Pill (3 Tombol)
│        │  ✨      🎙️      📋  │          │
│        │ Rapikan  Voice   Salin │      │
│        ╰────────────────────╯          │
╰────────────────────────────────────────╯
```

### Bagian 1: Hero Card Maskot & Info Konteks (Abstract Cut-Out)
- **Bentuk Abstrak (*Corner Cut-Out*):** Sudut **kanan atas** kartu tampak terpotong/cekung ke dalam (*inverted corner*), memberi ruang khusus untuk **ikon Settings (`⚙️`)** di luar kartu.
- **Gradient Mesh Acak (*Dynamic Theme Gradient*):**
  - Bukan gradasi lurus/datar 2 warna.
  - Menggunakan pola **mesh gradient acak & lembut** (seperti referensi *aurora mesh*), dengan **palet warna yang otomatis menyesuaikan tema warna maskot/model AI** (misalnya tema api Pixa yang menyala/pink/oranye, atau warna lain sesuai kustomisasi).
- **Maskot Api Pixa (Gaya Grokbot):**
  - Berada di sisi kiri kartu.
  - Animasi simpel & ekspresif pada **mata putihnya saja**: berkedip, melirik kiri/kanan, mengikuti arah kursor, sipit (*squint*), dan bereaksi saat diklik.
- **Teks Informasi (Statis & Bersih):**
  - Baris 1 (label kecil): `Current Context`
  - Baris 2 (tebal, menonjol): Nama konteks proyek aktif (contoh: `BACKEND API PIXA BLABLA`)
  - Baris 3 (subteks): Nama model AI aktif (contoh: `Gemini 4 Neon`)
- **Dropdown Gaya Bahasa (Sudut Kanan Bawah Kartu):**
  - Berupa tombol kapsul kecil bertuliskan gaya aktif (contoh: **`Singkat ▾`**).
  - Saat diklik, muncul dropdown berisi 3 pilihan:
    - **Singkat** — langsung ke inti masalah.
    - **Detail** — lebih lengkap dan terstruktur.
    - **Bug** — rapi untuk melaporkan kendala/error.
  - *Catatan: Pilihan ini tidak lagi berupa 3 tombol terpisah agar tampilan tetap bersih.*

### Bagian 2: Teks Perintah
- Label sederhana di atas kotak: `Teks Perintah :`
- Satu kotak input besar (*recessed soft surface*) dengan sudut membulat lembut untuk menampilkan hasil transkrip suara, mengetik langsung, atau mengedit hasil yang sudah dirapikan.
- Saat proses *Auto-refine* berjalan, kotak menampilkan efek *shimmer* halus.

### Bagian 3: Floating Bottom Dock (Hanya 3 Tombol)
Berbentuk **kapsul melayang (*floating pill*)** yang terinspirasi dari navigation bar minimalis, berisi **tepat 3 tombol**:
1. **Kiri — Rapikan** (`✨` / ikon *refine*): Merapikan teks perintah menjadi kalimat yang jelas, sopan, dan sesuai maksud asli.
2. **Tengah — Voice** (`🎙️` / ikon mikrofon): Mulai/hentikan rekam suara lokal (`Ctrl+Shift+Space`). Saat merekam, ikon berubah menjadi status aktif/gelombang suara.
3. **Kanan — Salin** (`📋` / ikon *copy*): Menyalin hasil perintah ke clipboard dalam sekali klik dengan umpan balik singkat (*"Disalin!"*).

---

## 3. Halaman Pengaturan (`⚙️`) — Pusat Semua Kontrol

Karena layar utama dibuat **pure bersih**, seluruh pengaturan, perpindahan konteks, riwayat, dan kustomisasi **dipindahkan ke dalam menu Settings (`⚙️`)**:

1. **Current Context**
   - Memilih atau mengubah proyek/konteks obrolan aktif (misalnya *Backend API Pixa*, *Landing Page*, *API Auth*).
2. **Model AI**
   - Dropdown untuk memilih model AI yang digunakan (contoh: *Gemini 4 Neon*, *Gemini 3*, *Claude 4.5*, *GPT-5*).
3. **Kustomisasi Maskot**
   - Memilih **warna maskot** (preset maupun *custom color picker*). Warna yang dipilih otomatis memengaruhi nuansa *random mesh gradient* di Hero Card.
   - Memilih **bentuk mata putih** (*Kapsul*, *Bulat*, *Sipit*).
   - Tombol tes ekspresi mata (*Kedip*, *Sipit*, *Melirik*, *Dengar*).
4. **Tema Tampilan**
   - Toggle **Dark Mode / White Mode**.
5. **Kontrol Jendela**
   - Toggle **Pin Always on Top** (agar notch tetap terbuka meski kursor menjauh).
   - Toggle **Auto-startup Windows**.
6. **Suara & Pemrosesan**
   - Toggle **Auto-refine setelah rekam**.
   - Dropdown **Bahasa** (contoh: *ID + EN Campur*).
   - Dropdown **Mikrofon**.
7. **Riwayat Perintah (History)**
   - Daftar perintah yang pernah dirapikan sebelumnya, lengkap dengan tombol **Muat ke Editor** dan **Salin**.

---

## 4. Aturan Visual & Estetika

| Elemen | White Mode | Dark Mode |
| :--- | :--- | :--- |
| Latar Notch | Putih bersih lembut (`#FFFFFF` / `#F9FAFC`) | Gelap elegan (`#0E1016`) |
| Kotak Teks Perintah | Abu sangat lembut (`#F1F4F9`) | Abu gelap recessed (`#12151E`) |
| Hero Card Gradient | Mesh acak pastel/cerah mengikuti warna maskot | Mesh acak luminous mengikuti warna maskot |
| Sudut Cekung & Cut-Out | Mengikuti warna latar Notch secara mulus | Mengikuti warna latar Notch secara mulus |
| Floating Bottom Pill | Gelap transparan (*glass pill*) / kontras lembut | Kaca gelap dengan border tipis halus |

---

## 5. Checklist Implementasi Berikutnya

- [ ] Terapkan layout 3 bagian persis seperti Figma (Hero Card *corner cut-out*, Teks Perintah, Floating Pill 3 tombol).
- [ ] Buat *random mesh gradient* pada Hero Card yang warna utamanya dinamis mengikuti warna maskot/tema.
- [ ] Pindahkan **Current Context**, **Model AI**, **Dark/Light Mode**, **Pin**, dan **History** ke dalam halaman **Settings (`⚙️`)**.
- [ ] Ubah pemilih gaya (**Singkat / Detail / Bug**) menjadi satu **dropdown `Singkat ▾`** di sudut kanan bawah Hero Card.
- [ ] Pertahankan *side-notch* kanan dengan sudut cekung atas-bawah serta interaksi *proximity hover-to-open*.