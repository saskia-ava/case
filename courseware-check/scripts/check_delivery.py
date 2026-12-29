"""Compare the intended standalone HTML with a ZIP entry without extracting it."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import zlib


def identity(stream):
    digest = hashlib.sha256()
    size = 0
    for block in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(block)
        size += len(block)
    return {'bytes': size, 'sha256': digest.hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html', type=Path)
    parser.add_argument('--zip', type=Path)
    parser.add_argument('--member', help='exact path inside ZIP')
    parser.add_argument('--max-bytes', type=int, help='inclusive limit for HTML')
    args = parser.parse_args()
    if args.member and not args.zip:
        parser.error('--member requires --zip')
    if args.max_bytes is not None and args.max_bytes < 0:
        parser.error('--max-bytes cannot be negative')
    errors = []
    report = {'html': str(args.html), 'errors': errors}
    try:
        with args.html.open('rb') as stream:
            report['file'] = identity(stream)
        if not report['file']['bytes']:
            errors.append('HTML 为空')
        if args.max_bytes is not None:
            report['limit'] = args.max_bytes
            if report['file']['bytes'] > args.max_bytes:
                errors.append('HTML 超过指定字节数')
        if args.zip:
            report['zip'] = str(args.zip)
            report['zip_bytes'] = args.zip.stat().st_size
            with zipfile.ZipFile(args.zip) as archive:
                files = [info for info in archive.infolist() if not info.is_dir()]
                report['entries'] = len(files)
                if len({info.filename for info in files}) != len(files):
                    errors.append('ZIP 存在重复路径')
                bad = archive.testzip()
                report['crc_ok'] = bad is None
                if bad is not None:
                    errors.append('ZIP 校验失败 ' + bad)
                hits = [info for info in files if
                        (info.filename == args.member if args.member else
                         info.filename.rsplit('/', 1)[-1] == args.html.name)]
                if len(hits) != 1:
                    errors.append('未找到唯一的同名文件，请用 --member 指定包内路径')
                    report['html_candidates'] = [info.filename for info in files
                        if info.filename.lower().endswith(('.htm', '.html'))][:20]
                else:
                    report['member'] = hits[0].filename
                    with archive.open(hits[0]) as stream:
                        report['packed_file'] = identity(stream)
                    if report['packed_file'] != report['file']:
                        errors.append('包内文件与目标 HTML 字节不同')
    except (OSError, RuntimeError, ValueError, zipfile.BadZipFile, EOFError, zlib.error) as exc:
        errors.append(str(exc))
    report['ok'] = not errors
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(bool(errors))


if __name__ == '__main__':
    sys.exit(main())
