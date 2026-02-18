import argparse
import hashlib
import sys
from collections import defaultdict
from pathlib import Path

def compute_hash(path: Path, hash_algo: str, block_size: int) -> str | None:
    try:
        hash_obj = hashlib.new(hash_algo)
        with open(path, 'rb') as f:
            for block in iter(lambda: f.read(block_size), b''):
                hash_obj.update(block)
        return hash_obj.hexdigest()
    except (OSError, PermissionError):
        return None

def find_duplicates(root: Path, recursive: bool, ignore_hidden: bool, hash_algo: str, block_size: int) -> dict[str, list[Path]]:
    files_by_size: dict[int, list[Path]] = defaultdict(list)
    iterator = root.rglob('*') if recursive else root.iterdir()
    for path in iterator:
        try:
            if path.is_file() and (not ignore_hidden or not path.name.startswith('.')):
                stat = path.stat()
                files_by_size[stat.st_size].append(path)
        except (OSError, PermissionError):
            pass
    dupe_groups: dict[str, list[Path]] = {}
    for size, paths in files_by_size.items():
        if len(paths) < 2:
            continue
        hash_to_paths: dict[str, list[Path]] = defaultdict(list)
        for path in paths:
            h = compute_hash(path, hash_algo, block_size)
            if h is not None:
                hash_to_paths[h].append(path)
        for h, group in hash_to_paths.items():
            if len(group) > 1:
                dupe_groups[h] = group
    return dupe_groups

def main() -> int:
    parser = argparse.ArgumentParser(
        description='Find duplicate files by content hash.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python src/main.py /path/to/scan
  python src/main.py . --no-recursive --include-hidden
        """
    )
    parser.add_argument(
        'directory', nargs='?', default='.',
        help='Directory to scan (default: current directory)'
    )
    parser.add_argument(
        '-r', '--recursive', action='store_true', default=True,
        help='Scan recursively (default)'
    )
    parser.add_argument(
        '--no-recursive', dest='recursive', action='store_false',
        help='Do not recurse into subdirectories'
    )
    parser.add_argument(
        '--hash-algo', '-H', choices=['md5', 'sha1', 'sha256'],
        default='sha256', help='Hash algorithm (default: sha256)'
    )
    parser.add_argument(
        '--ignore-hidden', '-I', action='store_true', default=True,
        help='Ignore hidden files (default)'
    )
    parser.add_argument(
        '--include-hidden', dest='ignore_hidden', action='store_false',
        help='Include hidden files (dotfiles)'
    )
    parser.add_argument(
        '--block-size', type=int, default=65536,
        help='Read block size for hashing (default: 64KB)'
    )
    args = parser.parse_args()

    root = Path(args.directory).expanduser().resolve()
    if not root.is_dir():
        print(f"Error: '{root}' is not a directory.", file=sys.stderr)
        return 1

    print(f"Scanning '{root}' {('recursively' if args.recursive else 'non-recursively')}...")
    dupe_groups = find_duplicates(root, args.recursive, args.ignore_hidden, args.hash_algo, args.block_size)

    if not dupe_groups:
        print("No duplicate files found.")
        return 0

    total_groups = len(dupe_groups)
    total_dupes = sum(len(paths) for paths in dupe_groups.values())
    space_saved = sum((len(paths) - 1) * paths[0].stat().st_size for paths in dupe_groups.values())

    sorted_groups = sorted(
        dupe_groups.items(),
        key=lambda kv: kv[1][0].stat().st_size,
        reverse=True
    )

    print(f"\nFound {total_groups} group(s) of duplicates:")
    for hash_val, paths in sorted_groups:
        size = paths[0].stat().st_size
        print(f"\n  [{len(paths)} files] {size:,} bytes each:")
        print(f"    Hash: {hash_val}")
        for path in sorted(paths):
            print(f"      {path}")

    print(f"\nSummary:")
    print(f"  Groups: {total_groups}")
    print(f"  Duplicate files: {total_dupes}")
    print(f"  Space reclaimable: {space_saved:,} bytes ({space_saved / 1024**2:.1f} MiB)")

    return 0

if __name__ == "__main__":
    sys.exit(main())
