import hashlib
import io
import os
from pathlib import Path
import stat
import subprocess
import sys
import unittest
from unittest import mock

from ch_uid_check.cli import PREFIXES, WEIGHTS, judge, main

ROOT = Path(__file__).resolve().parent.parent
BAD_CHECK = (1, b"error bad-check\n")


def success(token):
    return (0, b"ch-uid " + token + b"\n")


def run_cli(*args, data=None, module="ch_uid_check"):
    return subprocess.run([sys.executable, "-B", "-m", module, *args], input=data,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT)


class Tests(unittest.TestCase):
    def test_weights(self):
        self.assertEqual(WEIGHTS, (5, 4, 3, 2, 7, 6, 5, 4))

    def test_prefixes(self):
        self.assertEqual(PREFIXES, ("CHE", "ADM"))

    def test_example_products(self):
        products = [int(d) * w for d, w in zip("10932255", WEIGHTS)]
        self.assertEqual(products, [5, 0, 27, 6, 14, 12, 25, 20])
        self.assertEqual(sum(products), 109)

    def test_example_modulo(self):
        self.assertEqual(109, 9 * 11 + 10)
        self.assertEqual(11 - 109 % 11, 1)

    def test_example_only_digit_one(self):
        for digit in b"0123456789":
            token = b"CHE10932255" + bytes([digit])
            self.assertEqual(judge(token), success(token) if digit == 49 else BAD_CHECK)

    def test_second_digit_products(self):
        products = [int(d) * w for d, w in zip("11932255", WEIGHTS)]
        self.assertEqual(products, [5, 4, 27, 6, 14, 12, 25, 20])
        self.assertEqual((sum(products), sum(products) % 11, 11 - sum(products) % 11), (113, 3, 8))

    def test_reversed_weights_sum(self):
        total = sum(int(d) * w for d, w in zip("10932255", reversed(WEIGHTS)))
        self.assertEqual((total, total % 11, 11 - total % 11), (134, 2, 9))

    def test_reversed_digit_fails(self):
        self.assertEqual(judge(b"CHE109322559"), BAD_CHECK)
        self.assertEqual(judge(b"CHE109322551"), success(b"CHE109322551"))

    def test_result_ten_goal_zero(self):
        self.assertEqual((9 * 5, 11 - 45 % 11), (45, 10))
        self.assertEqual(judge(b"CHE900000000"), BAD_CHECK)

    def test_result_ten_all_endings(self):
        for digit in b"0123456789":
            self.assertEqual(judge(b"CHE90000000" + bytes([digit])), BAD_CHECK)

    def test_adm_result_ten_all_endings(self):
        for digit in b"0123456789":
            self.assertEqual(judge(b"ADM90000000" + bytes([digit])), BAD_CHECK)

    def test_result_ten_small_all_endings(self):
        self.assertEqual(3 * WEIGHTS[-1], 12)
        for digit in b"0123456789":
            self.assertEqual(judge(b"CHE00000003" + bytes([digit])), BAD_CHECK)

    def test_each_weight_position(self):
        for token in (b"CHE209322557", b"CHE119322558", b"CHE108322554", b"CHE109222553", b"CHE109332555", b"CHE109323556", b"CHE109322657", b"CHE109322568"):
            self.assertEqual(judge(token), success(token))
            self.assertEqual(judge(token[:-1] + b"1"), BAD_CHECK)

    def test_two_paths_usage(self):
        with mock.patch("ch_uid_check.cli.os.open", side_effect=AssertionError):
            with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
                self.assertEqual(main(["a", "b"]), 2)
                self.assertEqual(err.getvalue(), "usage: ch-uid-check <file>\n")
        self.assert_usage(run_cli("a", "b"))

    def assert_usage(self, result):
        self.assertEqual((result.returncode, result.stdout, result.stderr), (2, b"", b"usage: ch-uid-check <file>\n"))

    def test_import_does_not_run_main(self):
        result = subprocess.run([sys.executable, "-B", "-c", "import ch_uid_check.cli, ch_uid_check.__main__"], cwd=ROOT, capture_output=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))

    def test_clean_sample_stdout(self):
        result = run_cli("samples/clean.txt")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"ch-uid CHE109322551\n", b""))
        self.assertEqual(hashlib.md5(result.stdout).hexdigest(), "25648639a7f2ee5ceb6b7d3c822201df")

    def test_failing_sample_stdout(self):
        result = run_cli("samples/failing.txt")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (1, b"error bad-check\n", b""))
        self.assertEqual(hashlib.md5(result.stdout).hexdigest(), "de7b50bd37fe82697068743acd95f631")

    def mocked_main(self, lstat_result, open_effect=None, read_effect=None):
        output = io.BytesIO()
        stdout = mock.Mock(buffer=output)
        with mock.patch("sys.stdout", stdout), mock.patch("os.lstat", return_value=lstat_result), mock.patch("os.open", side_effect=open_effect) as opened, mock.patch("os.read", side_effect=read_effect), mock.patch("os.close") as closed:
            code = main(["file"])
        return code, output.getvalue(), opened, closed

    def test_symlink_does_not_open(self):
        result, output, opened, _ = self.mocked_main(mock.Mock(st_mode=stat.S_IFLNK), AssertionError("opened"))
        self.assertEqual((result, output), (1, b"error symlink\n"))
        opened.assert_not_called()

    def test_open_oserror_unreadable(self):
        result, output, _, _ = self.mocked_main(mock.Mock(st_mode=stat.S_IFREG), PermissionError())
        self.assertEqual((result, output), (1, b"error unreadable\n"))

    def test_read_oserror_unreadable(self):
        result, output, _, closed = self.mocked_main(mock.Mock(st_mode=stat.S_IFREG), [42], IsADirectoryError())
        self.assertEqual((result, output), (1, b"error unreadable\n"))
        closed.assert_called_once_with(42)

    def test_regular_non_digit_file_is_bad_char(self):
        result, output, _, closed = self.mocked_main(mock.Mock(st_mode=stat.S_IFREG), [42], [b"gitdir: unused\n"])
        self.assertEqual((result, output), (1, b"error bad-char\n"))
        closed.assert_called_once_with(42)

    def test_check_script_is_offline(self):
        path = ROOT / "check"
        self.assertTrue(path.stat().st_mode & stat.S_IXUSR)
        self.assertIn(b"python3 -B", path.read_bytes())
        self.assertNotIn(b"mktemp", path.read_bytes())

    def test_packaging_metadata(self):
        content = (ROOT / "pyproject.toml").read_text()
        for value in ('name = "ch-uid-check"', 'version = "0.1.0"', 'build-backend = "setuptools.build_meta"', 'description = "Check one saved Swiss UID offline."', 'requires-python = ">=3.9"', 'license = "MIT"', 'ch-uid-check = "ch_uid_check.cli:main"', 'Homepage = "https://github.com/bde-labs/ch-uid-check"', 'Issues = "https://github.com/bde-labs/ch-uid-check/issues"', '"setuptools>=77"', 'packages = ["ch_uid_check"]'):
            self.assertIn(value, content)

    def test_readme_text(self):
        content = (ROOT / "README.md").read_bytes()
        self.assertEqual(hashlib.md5(content).hexdigest(), "50c63be8b63daebdd2c57875ce3b9ef8")
        self.assertEqual(content.splitlines()[0], b"A saved Swiss UID is a three-letter prefix plus nine digits, and the ninth digit is 11 minus the remainder, or 0 when that remainder is 0.")

    def test_example_pass(self):
        self.assertEqual(judge(b'CHE109322551\n'), success(b'CHE109322551'))

    def test_example_pass_without_lf(self):
        self.assertEqual(judge(b'CHE109322551'), success(b'CHE109322551'))

    def test_adm_example_pass(self):
        self.assertEqual(judge(b'ADM109322551'), success(b'ADM109322551'))

    def test_second_digit_pass(self):
        self.assertEqual(judge(b'CHE119322558'), success(b'CHE119322558'))

    def test_remainder_zero_pass(self):
        self.assertEqual(judge(b'CHE000000000'), success(b'CHE000000000'))
        self.assertEqual(sum((digit - 48) * weight for digit, weight in zip(b'CHE000000000'[3:11], WEIGHTS)), 0)

    def test_adm_remainder_zero_pass(self):
        self.assertEqual(judge(b'ADM000000000'), success(b'ADM000000000'))

    def test_remainder_two_pass(self):
        self.assertEqual(judge(b'CHE000000069'), success(b'CHE000000069'))
        self.assertEqual(sum((digit - 48) * weight for digit, weight in zip(b'CHE000000069'[3:11], WEIGHTS)), 24)

    def test_remainder_three_pass(self):
        self.assertEqual(judge(b'CHE000000098'), success(b'CHE000000098'))
        self.assertEqual(sum((digit - 48) * weight for digit, weight in zip(b'CHE000000098'[3:11], WEIGHTS)), 36)

    def test_remainder_four_pass(self):
        self.assertEqual(judge(b'CHE000000017'), success(b'CHE000000017'))
        self.assertEqual(sum((digit - 48) * weight for digit, weight in zip(b'CHE000000017'[3:11], WEIGHTS)), 4)

    def test_remainder_five_pass(self):
        self.assertEqual(judge(b'CHE000000046'), success(b'CHE000000046'))
        self.assertEqual(sum((digit - 48) * weight for digit, weight in zip(b'CHE000000046'[3:11], WEIGHTS)), 16)

    def test_remainder_six_pass(self):
        self.assertEqual(judge(b'CHE000000075'), success(b'CHE000000075'))
        self.assertEqual(sum((digit - 48) * weight for digit, weight in zip(b'CHE000000075'[3:11], WEIGHTS)), 28)

    def test_remainder_seven_pass(self):
        self.assertEqual(judge(b'CHE000000164'), success(b'CHE000000164'))
        self.assertEqual(sum((digit - 48) * weight for digit, weight in zip(b'CHE000000164'[3:11], WEIGHTS)), 29)

    def test_remainder_eight_pass(self):
        self.assertEqual(judge(b'CHE000000023'), success(b'CHE000000023'))
        self.assertEqual(sum((digit - 48) * weight for digit, weight in zip(b'CHE000000023'[3:11], WEIGHTS)), 8)

    def test_remainder_nine_pass(self):
        self.assertEqual(judge(b'CHE000000052'), success(b'CHE000000052'))
        self.assertEqual(sum((digit - 48) * weight for digit, weight in zip(b'CHE000000052'[3:11], WEIGHTS)), 20)

    def test_remainder_ten_small_pass(self):
        self.assertEqual(judge(b'CHE000000081'), success(b'CHE000000081'))
        self.assertEqual(sum((digit - 48) * weight for digit, weight in zip(b'CHE000000081'[3:11], WEIGHTS)), 32)
        self.assertEqual(11 - 32 % 11, 1)

    def test_example_bad_last(self):
        self.assertEqual(judge(b'CHE109322550'), BAD_CHECK)

    def test_adm_example_bad_last(self):
        self.assertEqual(judge(b'ADM109322550'), BAD_CHECK)

    def test_second_digit_old_ninth(self):
        self.assertEqual(judge(b'CHE119322551'), BAD_CHECK)

    def test_remainder_zero_bad(self):
        self.assertEqual(judge(b'CHE000000001'), BAD_CHECK)

    def test_result_ten_goal_nine(self):
        self.assertEqual(judge(b'CHE900000009'), BAD_CHECK)

    def test_remainder_two_bad(self):
        self.assertEqual(judge(b'CHE000000060'), BAD_CHECK)

    def test_remainder_three_bad(self):
        self.assertEqual(judge(b'CHE000000090'), BAD_CHECK)

    def test_remainder_four_bad(self):
        self.assertEqual(judge(b'CHE000000010'), BAD_CHECK)

    def test_remainder_five_bad(self):
        self.assertEqual(judge(b'CHE000000040'), BAD_CHECK)

    def test_remainder_six_bad(self):
        self.assertEqual(judge(b'CHE000000070'), BAD_CHECK)

    def test_remainder_seven_bad(self):
        self.assertEqual(judge(b'CHE000000160'), BAD_CHECK)

    def test_remainder_eight_bad(self):
        self.assertEqual(judge(b'CHE000000020'), BAD_CHECK)

    def test_remainder_nine_bad(self):
        self.assertEqual(judge(b'CHE000000050'), BAD_CHECK)

    def test_remainder_ten_small_bad(self):
        self.assertEqual(judge(b'CHE000000080'), BAD_CHECK)

    def test_empty_bad_prefix(self):
        for raw in [b'']:
            self.assertEqual(judge(raw), (1, b'error bad-prefix\n'))

    def test_lone_lf_bad_prefix(self):
        for raw in [b'\n']:
            self.assertEqual(judge(raw), (1, b'error bad-prefix\n'))

    def test_short_prefix_bad_prefix(self):
        for raw in [b'C', b'CH']:
            self.assertEqual(judge(raw), (1, b'error bad-prefix\n'))

    def test_other_letters_bad_prefix(self):
        for raw in [b'XXX109322551']:
            self.assertEqual(judge(raw), (1, b'error bad-prefix\n'))

    def test_digits_before_prefix(self):
        for raw in [b'109322551CHE']:
            self.assertEqual(judge(raw), (1, b'error bad-prefix\n'))

    def test_digit_inside_prefix(self):
        for raw in [b'CH109322551']:
            self.assertEqual(judge(raw), (1, b'error bad-prefix\n'))

    def test_prefix_only_bad_length(self):
        for raw in [b'CHE', b'ADM']:
            self.assertEqual(judge(raw), (1, b'error bad-length\n'))

    def test_prefix_only_lf_bad_length(self):
        for raw in [b'CHE\n']:
            self.assertEqual(judge(raw), (1, b'error bad-length\n'))

    def test_eight_digits_bad_length(self):
        for raw in [b'CHE10932255']:
            self.assertEqual(judge(raw), (1, b'error bad-length\n'))

    def test_ten_digits_bad_length(self):
        for raw in [b'CHE1093225511']:
            self.assertEqual(judge(raw), (1, b'error bad-length\n'))

    def test_letter_in_numeric_bad_length(self):
        for raw in [b'CHE10932255A']:
            self.assertEqual(judge(raw), (1, b'error bad-length\n'))

    def test_sixty_four_letters_bad_prefix(self):
        for raw in [b'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA']:
            self.assertEqual(judge(raw), (1, b'error bad-prefix\n'))

    def test_sixty_four_digits_bad_prefix(self):
        for raw in [b'1111111111111111111111111111111111111111111111111111111111111111']:
            self.assertEqual(judge(raw), (1, b'error bad-prefix\n'))

    def test_sixty_three_digits_plus_lf_bad_prefix(self):
        for raw in [b'111111111111111111111111111111111111111111111111111111111111111\n']:
            self.assertEqual(judge(raw), (1, b'error bad-prefix\n'))

    def test_prefix_plus_61_digits_bad_length(self):
        for raw in [b'CHE1111111111111111111111111111111111111111111111111111111111111']:
            self.assertEqual(judge(raw), (1, b'error bad-length\n'))

    def test_prefix_plus_60_digits_plus_lf_bad_length(self):
        for raw in [b'CHE111111111111111111111111111111111111111111111111111111111111\n']:
            self.assertEqual(judge(raw), (1, b'error bad-length\n'))

    def test_does_not_truncate_valid_prefix(self):
        for raw in [b'CHE1093225510000000000000000000000000000000000000000000000000000']:
            self.assertEqual(judge(raw), (1, b'error bad-length\n'))

    def test_sixty_four_raw_with_lf_bad_length(self):
        for raw in [b'CHE109322551000000000000000000000000000000000000000000000000000\n']:
            self.assertEqual(judge(raw), (1, b'error bad-length\n'))

    def test_sixty_five_letters_too_large(self):
        for raw in [b'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA']:
            self.assertEqual(judge(raw), (1, b'error too-large\n'))

    def test_sixty_five_digits_too_large(self):
        for raw in [b'11111111111111111111111111111111111111111111111111111111111111111']:
            self.assertEqual(judge(raw), (1, b'error too-large\n'))

    def test_sixty_five_spaces_too_large(self):
        for raw in [b'                                                                 ']:
            self.assertEqual(judge(raw), (1, b'error too-large\n'))

    def test_valid_prefix_plus_padding_too_large(self):
        for raw in [b'CHE10932255100000000000000000000000000000000000000000000000000000']:
            self.assertEqual(judge(raw), (1, b'error too-large\n'))

    def test_lowercase_bad_char(self):
        for raw in [b'che109322551']:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_short_lowercase_bad_char(self):
        for raw in [b'che']:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_oecd_separators_not_stripped(self):
        for raw in [b'CHE-109.322.551']:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_space_bad_char(self):
        for raw in [b'CHE 109322551']:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_dot_bad_char(self):
        for raw in [b'CHE109322.551']:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_hyphen_on_bad_prefix_is_bad_char(self):
        for raw in [b'XXX-109322551']:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_second_lf_bad_char(self):
        for raw in [b'CHE109322551\n\n']:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_crlf_bad_char(self):
        for raw in [b'CHE109322551\r\n']:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_bare_cr_bad_char(self):
        for raw in [b'CHE109322551\r']:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_tab_bad_char(self):
        for raw in [b'\tCHE109322551']:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_nul_bad_char(self):
        for raw in [b'CHE109322551\x00']:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_en_dash_bad_char(self):
        for raw in ['\u2013HE109322551'.encode('utf-8')]:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_fullwidth_digit_bad_char(self):
        for raw in ['\uFF11HE109322551'.encode('utf-8')]:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_bom_bad_char(self):
        for raw in ['\ufeffCHE109322551'.encode('utf-8')]:
            self.assertEqual(judge(raw), (1, b'error bad-char\n'))

    def test_no_args_usage(self):
        self.assert_usage(run_cli(*()))

    def test_unknown_flag_usage(self):
        self.assert_usage(run_cli(*('--nope',)))

    def test_double_dash_usage(self):
        self.assert_usage(run_cli(*('--',)))

    def test_short_unknown_usage(self):
        self.assert_usage(run_cli(*('-n',)))

    def test_newline_in_flag_usage(self):
        self.assert_usage(run_cli(*('-\n',)))

    def test_help_with_path_is_usage(self):
        self.assert_usage(run_cli(*('-h', 'samples/clean.txt')))

    def test_help_short(self):
        result = run_cli('-h')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"ch-uid-check <file>\nCheck one saved Swiss UID.\n", b""))

    def test_help_long(self):
        result = run_cli('--help')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"ch-uid-check <file>\nCheck one saved Swiss UID.\n", b""))

    def test_dash_stdin_clean(self):
        result = run_cli("-", data=b'CHE109322551\n')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b'ch-uid CHE109322551\n', b""))

    def test_dash_stdin_failing(self):
        result = run_cli("-", data=b'CHE109322550\n')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (1, b'error bad-check\n', b""))

    def test_module_main_usage(self):
        self.assert_usage(run_cli(module='ch_uid_check'))

    def test_module_cli_usage(self):
        self.assert_usage(run_cli(module='ch_uid_check.cli'))

    def test_missing_path_unreadable(self):
        result = run_cli('samples/missing.txt')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (1, b"error unreadable\n", b""))

    def test_directory_unreadable(self):
        result = run_cli('tests')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (1, b"error unreadable\n", b""))

    def test_dot_git_path_unreadable(self):
        result = run_cli('.git')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (1, b"error unreadable\n", b""))
