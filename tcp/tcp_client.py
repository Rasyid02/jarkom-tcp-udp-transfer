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
    format_size,
)

DEFAULT_PORT = 5001
BUFFER_SIZE = 4096


def recv_exact(conn: socket.socket, num_bytes: int) -> bytes:
    data = bytearray()
    while len(data) < num_bytes:
        packet = conn.recv(num_bytes - len(data))
        if not packet:
            raise ConnectionError("Server menutup koneksi sebelum balasan diterima.")
        data.extend(packet)
    return bytes(data)


def send_file(server_ip: str, port: int, filepath: str) -> None:
    if not os.path.isfile(filepath):
        print(f"[!] File tidak ditemukan: {filepath}")
        sys.exit(1)

    filename = os.path.basename(filepath)
    filesize = os.path.getsize(filepath)
    file_hash = calculate_sha256(filepath)

    metadata = {
        "filename": filename,
        "filesize": filesize,
        "sha256": file_hash,
    }
    header_bytes = json.dumps(metadata).encode("utf-8")

    print("=== TCP File Transfer Client ===")
    print(f"Target Server : {server_ip}:{port}")
    print(f"File          : {filename} ({format_size(filesize)})")
    print(f"SHA-256 Asli  : {file_hash}")

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(30.0)

    try:
        sock.connect((server_ip, port))
        print("[+] Terhubung ke server. Mengirim data...")

        sock.sendall(struct.pack("!I", len(header_bytes)) + header_bytes)

        sent_bytes = 0
        start_time = time.perf_counter()

        with open(filepath, "rb") as f:
            while True:
                chunk = f.read(BUFFER_SIZE)
                if not chunk:
                    break
                sock.sendall(chunk)
                sent_bytes += len(chunk)

        resp_len = struct.unpack("!I", recv_exact(sock, 4))[0]
        response = json.loads(recv_exact(sock, resp_len).decode("utf-8"))
        total_elapsed = time.perf_counter() - start_time

        client_throughput = calculate_throughput_mbps(sent_bytes, total_elapsed)
        status_label = "UTUH (VALID)" if response["integrity_ok"] else "RUSAK / TIDAK LENGKAP"

        print("\n=== Hasil Pengujian TCP ===")
        print(f"Total Dikirim        : {sent_bytes} byte")
        print(f"Total Diterima Server: {response['received_bytes']} byte")
        print(f"Waktu Transfer Server: {response['elapsed_seconds']:.4f} detik")
        print(f"Waktu Total (Client) : {total_elapsed:.4f} detik")
        print(f"Throughput (Server)  : {response['throughput_mbps']:.4f} Mbps")
        print(f"Throughput (Client)  : {client_throughput:.4f} Mbps")
        print(f"SHA-256 Server       : {response['server_sha256']}")
        print(f"Status Integritas    : {status_label}")
    except Exception as err:
        print(f"[!] Gagal mengirim file: {err}")
    finally:
        sock.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TCP File Transfer Client")
    parser.add_argument("server_ip", help="Alamat IPv4 Laptop Server")
    parser.add_argument("filepath", help="Path file yang akan dikirim")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port TCP server (default: 5001)")
    args = parser.parse_args()
    send_file(args.server_ip, args.port, args.filepath)
