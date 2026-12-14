import hashlib
import os

BUFFER_HASH = 65536


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def calculate_sha256(filepath: str) -> str:
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        while True:
            chunk = f.read(BUFFER_HASH)
            if not chunk:
                break
            sha256.update(chunk)
    return sha256.hexdigest()


def format_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} TB"


def calculate_throughput_mbps(num_bytes: int, elapsed_seconds: float) -> float:
    if elapsed_seconds <= 0:
        return 0.0
    return (num_bytes * 8) / (elapsed_seconds * 1_000_000)


def generate_binary_file(filepath: str, size_bytes: int) -> None:
    chunk_size = 1024 * 1024  # 1 MB per penulisan
    remaining = size_bytes
    with open(filepath, "wb") as f:
        while remaining > 0:
            to_write = min(chunk_size, remaining)
            f.write(os.urandom(to_write))
            remaining -= to_write


def generate_test_files(output_dir: str = "test_files") -> None:
    ensure_dir(output_dir)
    samples = [
        ("sample_100kb.bin", 100 * 1024),
        ("sample_2mb.bin", 2 * 1024 * 1024),
        ("sample_10mb.bin", 10 * 1024 * 1024),
    ]

    print("=== Membuat File Uji (test_files) ===")
    for filename, size in samples:
        filepath = os.path.join(output_dir, filename)
        generate_binary_file(filepath, size)
        file_hash = calculate_sha256(filepath)
        print(f"[OK] {filename:<18} | {format_size(size):<10} | SHA-256: {file_hash}")


if __name__ == "__main__":
    generate_test_files()
