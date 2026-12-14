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
DEFAULT_PORT = 5002
OUTPUT_DIR = "received_files"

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


def receive_transfer(sock: socket.socket, client_addr: tuple, metadata: dict) -> None:
    filename = os.path.basename(metadata["filename"])
    filesize = int(metadata["filesize"])
    expected_hash = metadata["sha256"]
    total_packets = int(metadata["total_packets"])

    ensure_dir(OUTPUT_DIR)
    save_path = os.path.join(OUTPUT_DIR, f"udp_{filename}")

    print(f"\n[+] Sesi UDP dimulai dari {client_addr[0]}:{client_addr[1]}")
    print(f"    Menerima file : {filename} ({format_size(filesize)}, {total_packets} paket)")

    sock.sendto(pack_packet(PKT_META_ACK, 0), client_addr)
    sock.settimeout(3.0)

    received_bytes = 0
    seen_seqs = set()
    duplicate_packets = 0
    out_of_order_packets = 0
    max_seq = -1
    eof_received = False

    start_time = time.perf_counter()
    last_packet_time = start_time

    with open(save_path, "wb") as f:
        while True:
            try:
                raw, addr = sock.recvfrom(MAX_UDP_PACKET)
            except socket.timeout:
                print("    [!] Timeout menunggu paket lanjutan (kemungkinan EOF hilang).")
                break
            except ConnectionResetError:
                continue

            if addr != client_addr or len(raw) < HEADER_SIZE:
                continue

            pkt_type, seq, payload = unpack_packet(raw)

            if pkt_type == PKT_META:
                sock.sendto(pack_packet(PKT_META_ACK, 0), client_addr)
                continue
            elif pkt_type == PKT_EOF:
                eof_received = True
                break
            elif pkt_type == PKT_DATA:
                last_packet_time = time.perf_counter()
                f.write(payload)
                received_bytes += len(payload)

                if seq in seen_seqs:
                    duplicate_packets += 1
                else:
                    seen_seqs.add(seq)
                    if seq < max_seq:
                        out_of_order_packets += 1
                    else:
                        max_seq = seq

    elapsed = max(last_packet_time - start_time, 0.0001)
    unique_packets = len(seen_seqs)
    lost_packets = max(0, total_packets - unique_packets)
    loss_pct = (lost_packets / total_packets * 100.0) if total_packets > 0 else 0.0

    actual_hash = calculate_sha256(save_path)
    is_valid = (
        actual_hash == expected_hash
        and received_bytes == filesize
        and lost_packets == 0
    )
    throughput = calculate_throughput_mbps(received_bytes, elapsed)

    result = {
        "protocol": "UDP",
        "filename": filename,
        "expected_bytes": filesize,
        "received_bytes": received_bytes,
        "expected_packets": total_packets,
        "received_unique_packets": unique_packets,
        "lost_packets": lost_packets,
        "packet_loss_percent": round(loss_pct, 2),
        "duplicate_packets": duplicate_packets,
        "out_of_order_packets": out_of_order_packets,
        "eof_received": eof_received,
        "elapsed_seconds": round(elapsed, 4),
        "throughput_mbps": round(throughput, 4),
        "server_sha256": actual_hash,
        "integrity_ok": is_valid,
        "saved_path": save_path,
    }

    result_bytes = json.dumps(result).encode("utf-8")
    for _ in range(3):
        sock.sendto(pack_packet(PKT_RESULT, 0, result_bytes), client_addr)
        time.sleep(0.02)

    status_label = "UTUH (VALID)" if is_valid else "RUSAK / TIDAK LENGKAP"
    print(f"    Disimpan ke   : {save_path}")
    print(f"    Total Diterima: {received_bytes} / {filesize} byte")
    print(f"    Paket Unik    : {unique_packets} / {total_packets} (Hilang: {lost_packets} | {loss_pct:.2f}%)")
    print(f"    Out-of-Order  : {out_of_order_packets} | Duplikat: {duplicate_packets}")
    print(f"    Waktu Transfer: {elapsed:.4f} detik")
    print(f"    Throughput    : {throughput:.4f} Mbps")
    print(f"    SHA-256 Server: {actual_hash}")
    print(f"    Integritas    : {status_label}")


def start_server(host: str, port: int) -> None:
    udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp_sock.bind((host, port))
    udp_sock.settimeout(1.0)

    print(f"=== UDP File Transfer Server aktif di {host}:{port} ===")
    print("Menunggu datagram client... (Tekan Ctrl+C untuk berhenti)")

    try:
        while True:
            udp_sock.settimeout(1.0)
            try:
                raw, addr = udp_sock.recvfrom(MAX_UDP_PACKET)
            except socket.timeout:
                continue
            except ConnectionResetError:
                continue

            if len(raw) < HEADER_SIZE:
                continue

            pkt_type, _, payload = unpack_packet(raw)
            if pkt_type != PKT_META:
                continue

            try:
                metadata = json.loads(payload.decode("utf-8"))
                receive_transfer(udp_sock, addr, metadata)
            except Exception as err:
                print(f"[!] Error saat menangani {addr[0]}:{addr[1]} -> {err}")
    except KeyboardInterrupt:
        print("\n[*] UDP Server dihentikan oleh pengguna.")
    finally:
        udp_sock.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="UDP File Transfer Server")
    parser.add_argument("--host", default=DEFAULT_HOST, help="IP bind server (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port UDP (default: 5002)")
    args = parser.parse_args()
    start_server(args.host, args.port)
