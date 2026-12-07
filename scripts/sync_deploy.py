# Sync the 100bcards static site to pbhh.net.
#
#   python scripts/sync_deploy.py            # bump asset version, compare, upload changed files
#   python scripts/sync_deploy.py --dry-run  # only report what would change
#
# Compares md5 of index.html and every local js/css referenced by it against the
# remote copy, so only changed files are transferred. Run it from anywhere.
import argparse
import hashlib
import shlex
import subprocess
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bump_assets

ROOT = bump_assets.ROOT
SSH_OPTS = ['-o', 'KexAlgorithms=ecdh-sha2-nistp256', '-o', 'ConnectTimeout=20',
            '-o', 'StrictHostKeyChecking=accept-new']
SCP_OPTS = ['-O', '-o', 'KexAlgorithms=ecdh-sha2-nistp256', '-o', 'ConnectTimeout=20',
            '-o', 'StrictHostKeyChecking=accept-new']

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def md5_local(rel):
    return hashlib.md5((ROOT / rel).read_bytes()).hexdigest()


def ssh(host, command, timeout=120):
    r = subprocess.run(['ssh', *SSH_OPTS, host, command],
                       capture_output=True, text=True, encoding='utf-8', errors='replace',
                       timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f'ssh failed ({r.returncode}): {command}\n{r.stderr.strip()}')
    return r.stdout


def remote_md5(host, remote_root, rels):
    listed = ' '.join(shlex.quote(rel) for rel in rels)
    # 分开写：cd 失败要报错，缺文件则由 md5sum 自己跳过。
    cmd = f'cd {shlex.quote(remote_root)} || exit 2; md5sum -- {listed} 2>/dev/null || true'
    out = ssh(host, cmd)
    hashes = {}
    for line in out.splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2:
            hashes[parts[1].strip()] = parts[0]
    return hashes


def upload(host, remote_root, rels):
    dirs = sorted({str(PurePosixPath(rel).parent) for rel in rels if str(PurePosixPath(rel).parent) != '.'})
    if dirs:
        ssh(host, f'cd {shlex.quote(remote_root)} || exit 2; mkdir -p ' + ' '.join(shlex.quote(d) for d in dirs))
    for rel in rels:
        remote = f'{remote_root.rstrip("/")}/{rel}'
        r = subprocess.run(['scp', *SCP_OPTS, rel, f'{host}:{remote}'],
                           cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
                           errors='replace', timeout=600)
        if r.returncode != 0:
            raise RuntimeError(f'scp {rel} failed ({r.returncode}): {r.stderr.strip()}')
        print(f'  上传 {rel}')


def main():
    ap = argparse.ArgumentParser(description='把 100bcards 同步到 pbhh.net')
    ap.add_argument('--host', default='root@pbhh.net')
    ap.add_argument('--root', default='/root/100bcards')
    ap.add_argument('--dry-run', action='store_true', help='只显示差异，不上传')
    args = ap.parse_args()
    if not args.root.startswith('/'):
        raise SystemExit(f'远程路径必须以 / 开头（Git Bash 可能把它转成了 Windows 路径）：{args.root!r}')

    bid, assets = bump_assets.bump()
    files = ['index.html'] + assets
    print(f'本地 build {bid}，引用 {len(assets)} 个 js/css，共检查 {len(files)} 个文件')

    local = {rel: md5_local(rel) for rel in files}
    remote = remote_md5(args.host, args.root, files)

    changed = [rel for rel in files if remote.get(rel) != local[rel]]
    missing = [rel for rel in changed if rel not in remote]
    print(f'远程已有 {len(remote)}/{len(files)}，需要更新 {len(changed)} 个')
    for rel in changed:
        why = '远程缺失' if rel in missing else f"本地 {local[rel][:8]} ≠ 远程 {remote[rel][:8]}"
        print(f'  {rel:<28} {why}')
    if not changed:
        print('已经是最新，无需上传')
        return
    if args.dry_run:
        print('dry-run：未上传')
        return

    print('上传中…')
    upload(args.host, args.root, changed)

    after = remote_md5(args.host, args.root, changed)
    bad = [rel for rel in changed if after.get(rel) != local[rel]]
    if bad:
        raise SystemExit('上传后校验失败: ' + ', '.join(bad))
    print(f'完成：上传并校验 {len(changed)} 个文件，远程 build {bid}')


if __name__ == '__main__':
    main()
