import argparse
import json
import os
import socket
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common.utils import (
    calculate_sha256,
    calculate_throughput_mbps,
    ensure_dir,
    format_size,
)

DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 5001
BUFFER_SIZE = 4096
OUTPUT_DIR = "received_files"


def recv_exact(conn: socket.socket, num_bytes: int) -> bytes:
    data = bytearray()
    while len(data) < num_bytes:
        packet = conn.recv(num_bytes - len(data))
        if not packet:
            raise ConnectionError("Koneksi terputus sebelum seluruh data diterima.")
        data.extend(packet)
    return bytes(data)


def send_json(conn: socket.socket, payload: dict) -> None:
    raw = json.dumps(payload).encode("utf-8")
    conn.sendall(struct.pack("!I", len(raw)) + raw)


def handle_client(conn: socket.socket, addr: tuple) -> None:
    conn.settimeout(30.0)
    print(f"\n[+] Koneksi TCP diterima dari {addr[0]}:{addr[1]}")

    header_len = struct.unpack("!I", recv_exact(conn, 4))[0]
    metadata = json.loads(recv_exact(conn, header_len).decode("utf-8"))

    filename = os.path.basename(metadata["filename"])
    filesize = int(metadata["filesize"])
    expected_hash = metadata["sha256"]

    ensure_dir(OUTPUT_DIR)
    save_path = os.path.join(OUTPUT_DIR, f"tcp_{filename}")

    print(f"    Menerima file : {filename} ({format_size(filesize)})")

    received_bytes = 0
    remaining = filesize
    start_time = time.perf_counter()

    with open(save_path, "wb") as f:
        while remaining > 0:
            chunk = conn.recv(min(BUFFER_SIZE, remaining))
            if not chunk:
                raise ConnectionError("Koneksi terputus saat transfer file berlangsung.")
            f.write(chunk)
            received_bytes += len(chunk)
            remaining -= len(chunk)

    elapsed = time.perf_counter() - start_time
    actual_hash = calculate_sha256(save_path)
    is_valid = (actual_hash == expected_hash) and (received_bytes == filesize)
    throughput = calculate_throughput_mbps(received_bytes, elapsed)

    result = {
        "protocol": "TCP",
        "filename": filename,
        "expected_bytes": filesize,
        "received_bytes": received_bytes,
        "elapsed_seconds": round(elapsed, 4),
        "throughput_mbps": round(throughput, 4),
        "server_sha256": actual_hash,
        "integrity_ok": is_valid,
        "saved_path": save_path,
    }

    send_json(conn, result)

    status_label = "UTUH (VALID)" if is_valid else "RUSAK / TIDAK LENGKAP"
    print(f"    Disimpan ke   : {save_path}")
    print(f"    Total Diterima: {received_bytes} / {filesize} byte")
    print(f"    Waktu Transfer: {elapsed:.4f} detik")
    print(f"    Throughput    : {throughput:.4f} Mbps")
    print(f"    SHA-256 Server: {actual_hash}")
    print(f"    Integritas    : {status_label}")


def start_server(host: str, port: int) -> None:
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((host, port))
    server_sock.listen(5)
    server_sock.settimeout(1.0)

    print(f"=== TCP File Transfer Server aktif di {host}:{port} ===")
    print("Menunggu koneksi client... (Tekan Ctrl+C untuk berhenti)")

    try:
        while True:
            try:
                conn, addr = server_sock.accept()
            except socket.timeout:
                continue

            try:
                handle_client(conn, addr)
            except Exception as err:
                print(f"[!] Error saat menangani {addr[0]}:{addr[1]} -> {err}")
            finally:
                conn.close()
    except KeyboardInterrupt:
        print("\n[*] TCP Server dihentikan oleh pengguna.")
    finally:
        server_sock.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TCP File Transfer Server")
    parser.add_argument("--host", default=DEFAULT_HOST, help="IP bind server (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port TCP (default: 5001)")
    args = parser.parse_args()
    start_server(args.host, args.port)
