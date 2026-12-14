import argparse
import json
import math
import os
import socket
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common.utils import (
    calculate_sha256,
    calculate_throughput_mbps,
    format_size,
)

DEFAULT_PORT = 5002
DEFAULT_CHUNK_SIZE = 1024

HEADER_FMT = "!BI"
HEADER_SIZE = struct.calcsize(HEADER_FMT)
MAX_UDP_PACKET = 65535

PKT_META = 1
PKT_DATA = 2
PKT_EOF = 3
PKT_META_ACK = 4
PKT_RESULT = 5


def pack_packet(pkt_type: int, seq: int, payload: bytes = b"") -> bytes:
    return struct.pack(HEADER_FMT, pkt_type, seq) + payload


def unpack_packet(raw: bytes) -> tuple:
    pkt_type, seq = struct.unpack(HEADER_FMT, raw[:HEADER_SIZE])
    return pkt_type, seq, raw[HEADER_SIZE:]


def send_file(
    server_ip: str,
    port: int,
    filepath: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    delay_ms: float = 0.0,
) -> None:
    if not os.path.isfile(filepath):
        print(f"[!] File tidak ditemukan: {filepath}")
        sys.exit(1)

    filename = os.path.basename(filepath)
    filesize = os.path.getsize(filepath)
    file_hash = calculate_sha256(filepath)
    total_packets = math.ceil(filesize / chunk_size) if filesize > 0 else 0

    metadata = {
        "filename": filename,
        "filesize": filesize,
        "sha256": file_hash,
        "total_packets": total_packets,
        "chunk_size": chunk_size,
    }
    meta_bytes = json.dumps(metadata).encode("utf-8")
    server_addr = (server_ip, port)

    print("=== UDP File Transfer Client ===")
    print(f"Target Server : {server_ip}:{port}")
    print(f"File          : {filename} ({format_size(filesize)})")
    print(f"Chunk Size    : {chunk_size} byte ({total_packets} paket) | Delay: {delay_ms} ms")
    print(f"SHA-256 Asli  : {file_hash}")

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(2.0)

    try:
        meta_acked = False
        for attempt in range(1, 6):
            sock.sendto(pack_packet(PKT_META, 0, meta_bytes), server_addr)
            try:
                raw, _ = sock.recvfrom(MAX_UDP_PACKET)
                if len(raw) >= HEADER_SIZE:
                    pkt_type, _, _ = unpack_packet(raw)
                    if pkt_type == PKT_META_ACK:
                        meta_acked = True
                        break
            except (socket.timeout, ConnectionResetError):
                print(f"[!] Menunggu respon metadata server (percobaan {attempt}/5)...")

        if not meta_acked:
            print("[!] Server UDP tidak merespons. Pastikan udp_server.py aktif dan firewall UDP 5002 terbuka.")
            return

        print("[+] Server siap. Mengirim datagram UDP...")
        sent_bytes = 0
        seq = 0
        delay_sec = delay_ms / 1000.0
        start_time = time.perf_counter()

        with open(filepath, "rb") as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                sock.sendto(pack_packet(PKT_DATA, seq, chunk), server_addr)
                sent_bytes += len(chunk)
                seq += 1
                if delay_sec > 0:
                    time.sleep(delay_sec)

        send_elapsed = time.perf_counter() - start_time

        for _ in range(3):
            sock.sendto(pack_packet(PKT_EOF, seq), server_addr)
            time.sleep(0.02)

        sock.settimeout(10.0)
        response = None
        deadline = time.perf_counter() + 10.0

        while time.perf_counter() < deadline:
            try:
                raw, _ = sock.recvfrom(MAX_UDP_PACKET)
                if len(raw) >= HEADER_SIZE:
                    pkt_type, _, payload = unpack_packet(raw)
                    if pkt_type == PKT_RESULT:
                        response = json.loads(payload.decode("utf-8"))
                        break
            except (socket.timeout, ConnectionResetError):
                break

        if not response:
            print(f"[!] Pengiriman selesai ({send_elapsed:.4f} detik), namun laporan hasil dari server tidak diterima.")
            return

        client_throughput = calculate_throughput_mbps(sent_bytes, send_elapsed)
        status_label = "UTUH (VALID)" if response["integrity_ok"] else "RUSAK / TIDAK LENGKAP"

        print("\n=== Hasil Pengujian UDP ===")
        print(f"Total Dikirim        : {sent_bytes} byte ({seq} paket)")
        print(f"Total Diterima Server: {response['received_bytes']} byte ({response['received_unique_packets']} paket)")
        print(f"Paket Hilang (Loss)  : {response['lost_packets']} paket ({response['packet_loss_percent']:.2f}%)")
        print(f"Out-of-Order/Duplikat: {response['out_of_order_packets']} / {response['duplicate_packets']}")
        print(f"Waktu Kirim (Client) : {send_elapsed:.4f} detik")
        print(f"Waktu Terima (Server): {response['elapsed_seconds']:.4f} detik")
        print(f"Throughput (Client)  : {client_throughput:.4f} Mbps")
        print(f"Throughput (Server)  : {response['throughput_mbps']:.4f} Mbps")
        print(f"SHA-256 Server       : {response['server_sha256']}")
        print(f"Status Integritas    : {status_label}")
    except Exception as err:
        print(f"[!] Gagal mengirim file UDP: {err}")
    finally:
        sock.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="UDP File Transfer Client")
    parser.add_argument("server_ip", help="Alamat IPv4 Laptop Server")
    parser.add_argument("filepath", help="Path file yang akan dikirim")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port UDP server (default: 5002)")
    parser.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE, help="Ukuran chunk per datagram (default: 1024)")
    parser.add_argument("--delay", type=float, default=0.0, help="Jeda antar paket dalam ms (default: 0)")
    args = parser.parse_args()
    send_file(args.server_ip, args.port, args.filepath, args.chunk_size, args.delay)
