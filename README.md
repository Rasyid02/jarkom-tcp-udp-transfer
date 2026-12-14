# TCP vs UDP File Transfer (Socket Programming)

Implementasi aplikasi **Client-Server File Transfer** menggunakan **Socket Programming murni (Python)** untuk membandingkan karakteristik protokol **TCP (`SOCK_STREAM`)** dan **UDP (`SOCK_DGRAM`)** pada jaringan lokal (LAN / Wi-Fi).

Proyek ini disusun sebagai **Project Akhir Semester (UAS) Mata Kuliah Jaringan Komputer** — Program Studi S1 Informatika, Fakultas Ilmu Komputer, Universitas Pembangunan Nasional "Veteran" Jakarta.

---

## Fitur Utama

- **TCP File Transfer (`tcp_server.py` & `tcp_client.py`)**
  - Menggunakan *streaming socket* (`SOCK_STREAM`) pada port `5001`.
  - Menerapkan *framing* panjang header 4 byte (*Network Byte Order* / Big Endian `!I`) + metadata JSON.
  - Verifikasi integritas data otomatis menggunakan *hash* **SHA-256** serta pengukuran waktu transfer dan *throughput* (Mbps).
- **UDP File Transfer (`udp_server.py` & `udp_client.py`)**
  - Menggunakan *datagram socket* (`SOCK_DGRAM`) pada port `5002`.
  - Menerapkan header biner ringan 5 byte (`!BI`: tipe paket + *sequence number*) untuk melacak paket hilang (*packet loss*), duplikat, dan *out-of-order*.
  - Dilengkapi opsi `--chunk-size` dan `--delay` (ms) untuk eksperimen pengaruh laju pengiriman terhadap *packet loss*.
  - Penanganan hilangnya paket `EOF` menggunakan pengiriman ulang penanda akhir dan mekanisme *socket timeout*.
- **Utilitas Pengujian (`common/utils.py`)**
  - Generator otomatis 3 sampel file biner (`100 KB`, `2 MB`, `10 MB`).
  - Penghitung *checksum* SHA-256 dan *throughput* (Mbps).

---

## Struktur Direktori

```text
jarkom-tcp-udp-transfer/
├── common/
│   ├── __init__.py
│   └── utils.py          # Helper SHA-256, throughput, dan generator file uji
├── tcp/
│   ├── tcp_server.py     # Server penerima file berbasis TCP (port 5001)
│   └── tcp_client.py     # Client pengirim file berbasis TCP
├── udp/
│   ├── udp_server.py     # Server penerima file berbasis UDP (port 5002)
│   └── udp_client.py     # Client pengirim file berbasis UDP
├── test_files/           # Direktori file sampel uji (sisi Client)
├── received_files/       # Direktori file hasil terima (sisi Server)
├── .gitignore
└── README.md
```

---

## Persyaratan Lingkungan

- **Python 3.8+** (hanya menggunakan *standard library*: `socket`, `struct`, `json`, `hashlib`, `time`, `os`, `argparse`, `math` — tanpa instalasi dependensi eksternal).
- Minimal **2 komputer/laptop** dalam satu jaringan lokal yang sama (Wi-Fi / Ethernet LAN).
- **Wireshark** (opsional, disarankan di sisi Server untuk analisis paket).

---

## Persiapan Jaringan & Firewall (Windows)

Pastikan kedua perangkat berada dalam satu subnet dan port komunikasi dibuka pada **Laptop Server**:

```powershell
# Ubah profil jaringan ke Private (sesuaikan InterfaceAlias: "Wi-Fi" atau "Ethernet")
Set-NetConnectionProfile -InterfaceAlias "Wi-Fi" -NetworkCategory Private

# Buka port TCP 5001, UDP 5002, dan ICMPv4 (ping)
New-NetFirewallRule -DisplayName "UAS Jarkom TCP 5001" -Direction Inbound -Protocol TCP -LocalPort 5001 -Action Allow
New-NetFirewallRule -DisplayName "UAS Jarkom UDP 5002" -Direction Inbound -Protocol UDP -LocalPort 5002 -Action Allow
New-NetFirewallRule -DisplayName "Allow Ping ICMPv4" -Direction Inbound -Protocol ICMPv4 -IcmpType 8 -Action Allow
```

Cek alamat IPv4 Laptop Server dengan `ipconfig` (Windows) atau `ip -4 addr show` (Linux), lalu uji konektivitas dari Laptop Client menggunakan `ping <IP_SERVER>`.

---

## Cara Menjalankan

> **Catatan:** Seluruh perintah dijalankan dari direktori utama proyek (`jarkom-tcp-udp-transfer/`).

### 1. Buat Sampel File Uji (di Laptop Client)

```bash
python common/utils.py
```

Perintah ini akan membuat tiga file di folder `test_files/`:
- `sample_100kb.bin` (100 KB)
- `sample_2mb.bin` (2 MB)
- `sample_10mb.bin` (10 MB)

### 2. Pengujian TCP (Port 5001)

**Laptop Server:**
```bash
python tcp/tcp_server.py
```

**Laptop Client:**
```bash
python tcp/tcp_client.py <IP_SERVER> test_files/sample_100kb.bin
python tcp/tcp_client.py <IP_SERVER> test_files/sample_2mb.bin
python tcp/tcp_client.py <IP_SERVER> test_files/sample_10mb.bin
```

### 3. Pengujian UDP (Port 5002)

**Laptop Server:**
```bash
python udp/udp_server.py
```

**Laptop Client:**
```bash
python udp/udp_client.py <IP_SERVER> test_files/sample_100kb.bin
python udp/udp_client.py <IP_SERVER> test_files/sample_2mb.bin
python udp/udp_client.py <IP_SERVER> test_files/sample_10mb.bin

# Eksperimen opsional dengan jeda kirim 0.5 ms untuk menekan packet loss
python udp/udp_client.py <IP_SERVER> test_files/sample_2mb.bin --delay 0.5
```

---

## Filter Wireshark untuk Analisis

Jalankan *capture* pada antarmuka aktif (**Wi-Fi** atau **Ethernet**) di Laptop Server, lalu gunakan *display filter*:
- **Sesi TCP:** `tcp.port == 5001`
- **Sesi UDP:** `udp.port == 5002`

Gunakan menu **Statistics → Conversations** di Wireshark untuk membandingkan total paket, total byte, dan durasi aliran kedua protokol.

---

## Referensi Utama

- Davis, K., Turner, J. W., & Yocom, N. (2004). *The Definitive Guide to Linux Network Programming*. Apress. (Chapter 3: Socket Programming).
