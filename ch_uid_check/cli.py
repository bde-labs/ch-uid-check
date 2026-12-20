import os
import sys

WEIGHTS = (5, 4, 3, 2, 7, 6, 5, 4)
PREFIXES = ("CHE", "ADM")


def judge(raw: bytes) -> tuple:
    if len(raw) == 65:
        return 1, b"error too-large\n"
    if raw.endswith(b"\n"):
        raw = raw[:-1]
    if any(not (65 <= byte <= 90 or 48 <= byte <= 57) for byte in raw):
        return 1, b"error bad-char\n"
    if raw[:3] not in (b"CHE", b"ADM"):
        return 1, b"error bad-prefix\n"
    digits = raw[3:]
    if len(digits) != 9 or any(not 48 <= byte <= 57 for byte in digits):
        return 1, b"error bad-length\n"
    remainder = sum((digit - 48) * weight for digit, weight in zip(digits, WEIGHTS)) % 11
    required = 11 - remainder if remainder else 0
    if required == 10 or digits[8] - 48 != required:
        return 1, b"error bad-check\n"
    return 0, b"ch-uid " + raw + b"\n"


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if len(argv) != 1 or (argv[0].startswith("-") and argv[0] not in ("-", "-h", "--help")):
        sys.stderr.write("usage: ch-uid-check <file>\n")
        return 2
    path = argv[0]
    if path in ("-h", "--help"):
        sys.stdout.write("ch-uid-check <file>\nCheck one saved Swiss UID.\n")
        return 0
    if path == "-":
        try:
            raw = sys.stdin.buffer.read(65)
        except OSError:
            sys.stdout.buffer.write(b"error unreadable\n")
            return 1
    else:
        if os.path.islink(path):
            sys.stdout.buffer.write(b"error symlink\n")
            return 1
        try:
            fd = os.open(path, os.O_RDONLY)
            try:
                raw = os.read(fd, 65)
            finally:
                os.close(fd)
        except OSError:
            sys.stdout.buffer.write(b"error unreadable\n")
            return 1
    code, output = judge(raw)
    sys.stdout.buffer.write(output)
    return code


if __name__ == "__main__":
    sys.exit(main())
