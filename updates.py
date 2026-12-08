"""Only published, non-prerelease GitHub releases with a Windows installer qualify."""
import json
import re
import threading
import time
import urllib.error
import urllib.request
from flask import jsonify
from version import APP_VERSION, REPOSITORY

_lock = threading.Lock()
_cached = None
_cached_at = 0


def version_tuple(value):
    match = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)', value or '')
    return tuple(map(int, match.groups())) if match else None


def release_update(release):
    current = version_tuple(APP_VERSION)
    remote = version_tuple(release.get('tag_name'))
    if release.get('draft') is not False or release.get('prerelease') is not False or not release.get('published_at') or not remote or remote <= current:
        return None
    tag = release['tag_name']
    prefix = f'https://github.com/{REPOSITORY}/releases/download/{tag}/'
    expected = f'Ajde-Setup-{".".join(map(str, remote))}.exe'
    for asset in release.get('assets', []):
        if asset.get('name') == expected and asset.get('state') == 'uploaded' and asset.get('browser_download_url') == prefix + expected:
            return dict(version='.'.join(map(str, remote)), download_url=asset['browser_download_url'],
                        release_url=f'https://github.com/{REPOSITORY}/releases/tag/{tag}',
                        notes=str(release.get('body') or '')[:6000])
    return None


def check_updates():
    request = urllib.request.Request(f'https://api.github.com/repos/{REPOSITORY}/releases/latest',
        headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'Ajde/' + APP_VERSION,
                 'X-GitHub-Api-Version': '2022-11-28'})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            release = json.loads(response.read(1_000_001))
        return dict(current_version=APP_VERSION, available=release_update(release), status='ok')
    except urllib.error.HTTPError as error:
        return dict(current_version=APP_VERSION, available=None, status='ok' if error.code == 404 else 'unavailable')
    except (OSError, ValueError, TypeError, AttributeError):
        return dict(current_version=APP_VERSION, available=None, status='unavailable')


def register_updates(app):
    @app.get('/api/updates')
    def updates():
        global _cached, _cached_at
        with _lock:
            if _cached is None or time.monotonic() - _cached_at > 60:
                _cached = check_updates()
                _cached_at = time.monotonic()
            return jsonify(_cached)
