#!/usr/bin/env python3
"""Discover Zig releases, package validated docsets, and publish Dash feeds."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
from urllib.parse import quote
from xml.etree import ElementTree as ET
from adapters import REGISTRY
from fetch import download

ROOT = Path(__file__).resolve().parent
POLICY = json.loads((ROOT / 'release-policy.json').read_text())


def version_key(version):
    if not re.fullmatch(r'(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)', version):
        raise ValueError('Expected a stable Zig version: ' + version)
    return tuple(map(int, version.split('.')))


def gh(*args, data=None):
    return subprocess.check_output(['gh', *args], input=data, text=True).strip()


def tag_for(version):
    version_key(version)
    return f'docset-{version}-r{POLICY["artifact_revision"]}'


def candidates(releases, published, requested=''):
    minimum = version_key(POLICY['minimum_version'])
    available = {v for v in releases if re.fullmatch(r'\d+\.\d+\.\d+', v) and version_key(v) >= minimum}
    versions = [v.strip() for v in requested.split(',') if v.strip()] if requested else sorted(available, key=version_key)
    for v in versions:
        version_key(v)
        if v not in available:
            raise ValueError('Version is not in the official stable release index: ' + v)
    pending = [v for v in dict.fromkeys(versions) if tag_for(v) not in published]
    return {'versions': [v for v in pending if v in REGISTRY], 'unsupported': [v for v in pending if v not in REGISTRY]}


def discover(repository, requested):
    releases = json.loads(download('https://ziglang.org/download/index.json'))
    published = json.loads(gh('release', 'list', '--repo', repository, '--limit', '1000', '--json', 'tagName,isDraft'))
    return candidates(releases, {r['tagName'] for r in published if not r['isDraft']}, requested)


def feed(version, url):
    root = ET.Element('entry')
    ET.SubElement(root, 'version').text = f'{version}.{POLICY["artifact_revision"]}'
    ET.SubElement(root, 'url').text = url
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


def archive_docset(docset, archive):
    """Create a reproducible archive, omitting viewer-generated caches."""
    ignored = {'.DS_Store', 'optimizedIndex.dsidx', 'searchKitIndex.dsidx'}
    with archive.open('wb') as raw, gzip.GzipFile(fileobj=raw, mode='wb', filename='', mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode='w') as tar:
            for p in [docset] + sorted(docset.rglob('*')):
                if p.name in ignored:
                    continue
                if p.is_symlink():
                    raise ValueError('Docset archive must not contain symlinks')
                info = tar.gettarinfo(str(p), arcname=str(Path(docset.name) / p.relative_to(docset)))
                info.uid = info.gid = info.mtime = 0
                info.uname = info.gname = ''
                info.mode = 0o755 if p.is_dir() else 0o644
                if p.is_file():
                    with p.open('rb') as stream:
                        tar.addfile(info, stream)
                else:
                    tar.addfile(info)


def package(docset, output, version, repository):
    version_key(version)
    report = json.loads((docset / 'build-report.json').read_text())
    if report.get('version') != version or not report.get('validation', {}).get('passed'):
        raise ValueError('A successful full validation stamp is required before packaging')
    for metric, minimum in {'symbolPages': 20000, 'sourcePages': 300, 'indexEntries': 30000}.items():
        if report.get(metric, 0) < minimum:
            raise ValueError(f'Coverage regression: {metric} is below {minimum}')
    if not (docset / 'provenance.json').is_file():
        raise ValueError('Official download provenance is required for published builds')
    output.mkdir(parents=True, exist_ok=False)
    name = f'Zig-{version}.tgz'
    archive_docset(docset, output / name)
    shutil.copy2(docset / 'build-report.json', output / 'build-report.json')
    shutil.copy2(docset / 'provenance.json', output / 'provenance.json')
    shutil.copy2(docset / 'Contents/Resources/LICENSE', output / 'ZIG_LICENSE')
    url = f'https://github.com/{repository}/releases/download/{tag_for(version)}/{name}'
    (output / 'Zig.xml').write_bytes(feed(version, url))
    checksums = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(output.iterdir()) if p.is_file()}
    manifest = {'version': version, 'revision': POLICY['artifact_revision'], 'tag': tag_for(version), 'repository': repository,
                'commit': gh('api', f'repos/{repository}/commits/{os.environ.get("GITHUB_SHA", "main")}', '--jq', '.sha'),
                'archive': name, 'archiveUrl': url, 'checksums': checksums}
    (output / 'release-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    checksums['release-manifest.json'] = hashlib.sha256((output / 'release-manifest.json').read_bytes()).hexdigest()
    (output / 'SHA256SUMS').write_text(''.join(f'{digest}  {name}\n' for name, digest in checksums.items()))
    return manifest


def published_releases(repository):
    rows = json.loads(gh('release', 'list', '--repo', repository, '--limit', '1000', '--json', 'tagName,isDraft'))
    found = []
    for row in rows:
        match = re.fullmatch(r'docset-(\d+\.\d+\.\d+)-r(\d+)', row['tagName'])
        if match and not row['isDraft']:
            found.append((version_key(match[1]), int(match[2]), match[1], row['tagName']))
    return sorted(found)


def refresh_feeds(repository):
    releases = published_releases(repository)
    if not releases:
        return
    selected = {}
    for _, revision, version, tag in releases:
        selected[version] = (revision, tag)
    # Dedicated branch provides stable raw feed URLs without modifying source.
    try:
        head = json.loads(gh('api', f'repos/{repository}/git/ref/heads/feeds'))['object']['sha']
    except subprocess.CalledProcessError:
        head = gh('api', f'repos/{repository}/commits/main', '--jq', '.sha')
        gh('api', f'repos/{repository}/git/refs', '--method', 'POST', '-f', 'ref=refs/heads/feeds', '-f', f'sha={head}')
    tree = []
    for version, (revision, tag) in selected.items():
        url = f'https://github.com/{repository}/releases/download/{tag}/Zig-{version}.tgz'
        root = ET.Element('entry')
        ET.SubElement(root, 'version').text = f'{version}.{revision}'
        ET.SubElement(root, 'url').text = url
        content = ET.tostring(root, encoding='unicode', xml_declaration=True)
        tree.append({'path': f'{version}.xml', 'mode': '100644', 'type': 'blob', 'content': content})
    latest = releases[-1][2]
    tree.append({**next(t for t in tree if t['path'] == latest + '.xml'), 'path': 'latest.xml'})
    tree.append({'path': 'README.md', 'mode': '100644', 'type': 'blob', 'content': '# Zig Dash feeds\n\nLatest: ' + latest + '\n\n' + '\n'.join(f'- [{v}]({v}.xml)' for v in selected) + '\n'})
    # A root tree contains feeds only. The ref update is a compare-and-swap;
    # workflow publication is also serialized in one job.
    tree_sha = json.loads(gh('api', f'repos/{repository}/git/trees', '--method', 'POST', '--input', '-', data=json.dumps({'tree': tree})))['sha']
    current_tree = gh('api', f'repos/{repository}/git/commits/{head}', '--jq', '.tree.sha')
    if current_tree == tree_sha:
        return
    commit = json.loads(gh('api', f'repos/{repository}/git/commits', '--method', 'POST', '--input', '-', data=json.dumps({'message': 'Update validated Dash feeds', 'tree': tree_sha, 'parents': [head]})))['sha']
    gh('api', f'repos/{repository}/git/refs/heads/feeds', '--method', 'PATCH', '-f', f'sha={commit}', '-F', 'force=false')


def publish(directory, repository):
    for manifest_file in sorted(directory.rglob('release-manifest.json')):
        p = manifest_file.parent
        manifest = json.loads(manifest_file.read_text())
        version = manifest['version']
        if manifest['repository'] != repository or manifest['tag'] != tag_for(version) or version not in REGISTRY:
            raise ValueError('Unexpected release manifest')
        for name, expected in manifest['checksums'].items():
            if Path(name).name != name or hashlib.sha256((p / name).read_bytes()).hexdigest() != expected:
                raise ValueError('Artifact checksum mismatch: ' + name)
        tag = manifest['tag']
        try:
            existing = json.loads(gh('release', 'view', tag, '--repo', repository, '--json', 'isDraft'))
            if not existing['isDraft']:
                print('Already published:', tag)
                continue
        except subprocess.CalledProcessError:
            gh('release', 'create', tag, '--repo', repository, '--draft', '--target', manifest['commit'],
               '--title', f'Zig {version} Dash docset (revision {manifest["revision"]})',
               '--notes', 'Static Zig documentation with native search context and table of contents. Includes official source provenance, validation report, license, and checksums. Subscribe using Zig.xml or the feeds branch.')
        gh('release', 'upload', tag, '--repo', repository, '--clobber', *[str(f) for f in sorted(p.iterdir()) if f.is_file()])
        gh('release', 'edit', tag, '--repo', repository, '--draft=false', '--latest=false')
        print('Published:', tag)
    refresh_feeds(repository)
    releases = published_releases(repository)
    if releases:
        gh('release', 'edit', releases[-1][3], '--repo', repository, '--latest')


def request_repairs(versions, repository, run_url):
    issues = json.loads(gh('issue', 'list', '--repo', repository, '--state', 'open', '--limit', '1000', '--json', 'title'))
    titles = {i['title'] for i in issues}
    for version in sorted(set(versions), key=version_key):
        title = f'Parser support required for Zig {version}'
        if title not in titles:
            body = f'The release pipeline could not publish Zig {version}.\n\nRun and logs: {run_url}\n\nUpdate the version adapter/parser, add regression coverage, and validate a full build before publishing. The repair workflow can create a patch PR when OPENAI_API_KEY is configured.\n'
            gh('issue', 'create', '--repo', repository, '--title', title, '--body', body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['discover', 'package', 'publish', 'request-repairs'])
    parser.add_argument('--repository', default=os.environ.get('GITHUB_REPOSITORY', 'ldelossa/zig-dash-generator'))
    parser.add_argument('--versions', default='')
    parser.add_argument('--version')
    parser.add_argument('--docset', type=Path)
    parser.add_argument('--directory', type=Path)
    parser.add_argument('--github-output', type=Path)
    parser.add_argument('--run-url', default='')
    args = parser.parse_args()
    if args.command == 'discover':
        result = discover(args.repository, args.versions)
        if args.github_output:
            with args.github_output.open('a') as f:
                for k, v in result.items():
                    f.write(k + '=' + json.dumps(v, separators=(',', ':')) + '\n')
        print(json.dumps(result))
    elif args.command == 'package':
        print(json.dumps(package(args.docset, args.directory, args.version, args.repository), indent=2))
    elif args.command == 'publish':
        publish(args.directory, args.repository)
    else:
        request_repairs([v for v in args.versions.split(',') if v], args.repository, args.run_url)

if __name__ == '__main__':
    main()
