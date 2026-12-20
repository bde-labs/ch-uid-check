A saved Swiss UID is a three-letter prefix plus nine digits, and the ninth digit is 11 minus the remainder, or 0 when that remainder is 0.

[![Checks](https://github.com/bde-labs/ch-uid-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/ch-uid-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![MIT](https://img.shields.io/badge/license-MIT-green)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/ch-uid-check ch-uid-check samples/clean.txt
pipx install git+https://github.com/bde-labs/ch-uid-check
python3 -B -m ch_uid_check samples/clean.txt
```

```text
ch-uid CHE109322551
```

The failing sample prints:

```text
error bad-check
```

## What it checks

The file holds one token. One trailing line feed is optional. The token is CHE or ADM plus nine ASCII digits. The first eight digits use weights 5, 4, 3, 2, 7, 6, 5, and 4 from the left. If the sum divides by 11, the ninth digit is 0. Otherwise the ninth digit is 11 minus the remainder. A difference of 10 is rejected. A dot, a hyphen, a space, or a lowercase letter is rejected. The tool does not look up a register.

The worked token CHE109322551 has products 5, 0, 27, 6, 14, 12, 25, and 20. The sum is 109. 109 divided by 11 leaves remainder 10, and 11 minus 10 is 1.

## Scope and non-goals

The tool reads one saved file or standard input. It does not check an OASI number, strip punctuation, or treat a difference of 10 as a digit. It does not multiply from the right. It does not claim a catalogue status for the 2021-07-02 text.

## Contributing

Issues, fixtures, and pull requests are welcome. From this directory, run `bash check`. The tests use the Python standard library and need no network.
