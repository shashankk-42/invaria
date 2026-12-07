"""Bounded static ingestion. Repository code is never installed or executed."""

import asyncio
import hashlib
import re
from pathlib import Path, PurePosixPath
from urllib.parse import quote

import httpx

from .config import settings
from .http_client import read_body, read_json

EXCLUDED = {"node_modules", ".git", ".next", "dist", "build", "coverage", "vendor", ".venv", "venv"}
EXTENSIONS = {
    ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".py", ".html", ".sql", ".prisma", ".json",
    ".yml", ".yaml", ".toml", ".ini",
}
FIXTURES = settings.fixture_dir
GITHUB_API_HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "Invaria-local",
    "X-GitHub-Api-Version": "2022-11-28",
}


def parse_github_url(value: str) -> tuple[str, str]:
    match = re.fullmatch(r"https://github\.com/([A-Za-z0-9_-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?", value)
    if not match or match[2] in {".", ".."}:
        raise ValueError(
            "Use a public https://github.com/owner/repository URL without a branch or credentials."
        )
    return match[1], match[2]


def _github_error(response: httpx.Response, owner: str, repo: str) -> ValueError:
    """Turn GitHub's deliberately ambiguous API responses into useful local feedback."""
    repository_name = f"{owner}/{repo}"
    if response.status_code == 404:
        return ValueError(
            f"GitHub cannot find the public repository {repository_name}. "
            "Check the owner/repository name or make the repository public."
        )
    if response.status_code in {401, 403, 429}:
        remaining = response.headers.get("X-RateLimit-Remaining")
        if remaining == "0" or response.status_code == 429:
            return ValueError("GitHub's public API rate limit has been reached. Wait a few minutes and retry.")
        return ValueError("GitHub did not allow this repository request. Retry shortly.")
    return ValueError(f"GitHub could not read {repository_name} (HTTP {response.status_code}).")


def github_client(timeout):
    return httpx.AsyncClient(
        timeout=timeout, follow_redirects=False,
        headers={**GITHUB_API_HEADERS, "Accept-Encoding": "identity"},
    )


async def github_json(client, url, owner, repo, *, limit=2 * 1024 * 1024, params=None):
    async with client.stream("GET", url, params=params) as response:
        if response.status_code == 409 and "/commits/" in url:
            raise ValueError("Repository is empty.")
        if response.status_code != 200:
            raise _github_error(response, owner, repo)
        return await read_json(response, limit)


async def default_branch(client, owner, repo):
    metadata = await github_json(client, f"https://api.github.com/repos/{owner}/{repo}", owner, repo)
    branch = metadata.get("default_branch")
    if metadata.get("private") is not False or not isinstance(branch, str) or not branch:
        raise ValueError(f"GitHub cannot read the public repository {owner}/{repo}.")
    return branch


def verify_public_github_repository(repository: str) -> str:
    """Reject missing or private repositories before creating a scan record."""
    owner, repo = parse_github_url(repository)

    async def verify():
        async with asyncio.timeout(20), github_client(20) as client:
            return await default_branch(client, owner, repo)

    return asyncio.run(verify())


def excluded(path):
    return (
        any(part.casefold() in EXCLUDED for part in path.parts)
        or path.suffix not in EXTENSIONS
        or path.name.endswith((".min.js", ".d.ts"))
        or path.name in {"package-lock.json", "pnpm-lock.yaml"}
    )


def inventory(root: Path) -> tuple[dict[str, str], list[str]]:
    files, warnings = {}, []
    total = 0
    root = root.resolve()
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if excluded(rel) or path.is_symlink() or not path.is_file():
            continue
        if not path.resolve().is_relative_to(root):
            continue
        if path.stat().st_size > settings.max_file_bytes:
            warnings.append(f"Skipped oversized file: {rel.as_posix()}")
            continue
        raw = path.read_bytes()
        total += len(raw)
        if len(files) >= settings.max_files or total > settings.max_total_bytes:
            raise ValueError("Repository exceeds source analysis limits. Scan a smaller repository.")
        try:
            files[rel.as_posix()] = raw.decode("utf-8")
        except UnicodeDecodeError:
            warnings.append(f"Skipped non-UTF-8 file: {rel.as_posix()}")
    return files, warnings


def ingest(source: str, repository: str, dest: Path) -> tuple[dict[str, str], list[str], str]:
    if source == "fixture":
        if repository not in {
            "bola-vulnerable",
            "bola-fixed",
            "injection-vulnerable",
            "injection-fixed",
            "secrets-vulnerable",
            "secrets-fixed",
            "business-vulnerable",
            "business-fixed",
            "business-controls",
        }:
            raise ValueError("Unknown fixture.")
        files, warnings = inventory(FIXTURES / repository)
        dest.mkdir(parents=True, exist_ok=True, mode=0o700)
        for name, content in files.items():
            out = dest / name
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(content.encode("utf-8"))
        return files, warnings, "fixture-v1"
    owner, repo = parse_github_url(repository)
    try:
        return asyncio.run(ingest_github(owner, repo, dest))
    except TimeoutError as exc:
        raise ValueError("GitHub did not deliver the source snapshot within its time limit.") from exc
    except httpx.HTTPError as exc:
        raise ValueError("GitHub could not deliver the source snapshot. Retry shortly.") from exc


async def ingest_github(owner, repo, dest):
    async with asyncio.timeout(120), github_client(20) as client:
        branch = await default_branch(client, owner, repo)
        api = f"https://api.github.com/repos/{owner}/{repo}"
        commit = await github_json(client, f"{api}/commits/{quote(branch, safe='')}", owner, repo)
        sha = commit.get("sha")
        if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha):
            raise ValueError("Invalid GitHub commit response.")
        tree = await github_json(
            client, f"{api}/git/trees/{sha}", owner, repo,
            limit=8 * 1024 * 1024, params={"recursive": "1"},
        )
        if tree.get("truncated") or not isinstance(tree.get("tree"), list):
            raise ValueError("GitHub returned an incomplete file tree. Scan a smaller repository.")
        entries, warnings = [], []
        total = 0
        for entry in tree["tree"]:
            path = PurePosixPath(entry["path"])
            if entry["type"] != "blob" or entry.get("mode") == "120000" or excluded(path):
                continue
            # The same snapshot must be safe to materialize on Linux and Windows.
            if path.is_absolute() or path.as_posix() != entry["path"] or any(
                part in {".", ".."} or part.endswith((" ", ".")) or re.search(r'[\x00-\x1f<>:"\\|?*]', part)
                or re.fullmatch(r"(?:CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³])(?:\..*)?", part, re.I)
                for part in path.parts
            ):
                raise ValueError("Unsafe repository path rejected.")
            size = entry.get("size")
            blob = entry.get("sha")
            if type(size) is not int or size < 0 or not isinstance(blob, str) or not re.fullmatch(r"[a-f0-9]{40}", blob):
                raise ValueError("Invalid GitHub blob metadata.")
            if size > settings.max_file_bytes:
                warnings.append(f"Skipped oversized file: {path}")
                continue
            entries.append((path.as_posix(), size, blob))
            total += size
            if len(entries) > settings.max_files or total > min(settings.max_total_bytes, settings.max_repo_bytes):
                raise ValueError("Repository exceeds source analysis limits. Scan a smaller repository.")

        dest.mkdir(parents=True, exist_ok=True, mode=0o700)
        snapshot_root = dest.resolve()
        slots = asyncio.Semaphore(6)

        async def download(name, size, blob):
            async with slots:
                url = f"https://raw.githubusercontent.com/{owner}/{repo}/{sha}/{quote(name, safe='/')}"
                async with client.stream("GET", url, headers={"Accept": "*/*"}) as response:
                    response.raise_for_status()
                    body = await read_body(response, size)
                digest = hashlib.sha1(f"blob {len(body)}\0".encode(), usedforsecurity=False)
                digest.update(body)
                if len(body) != size or digest.hexdigest() != blob:
                    raise ValueError("Source file did not match the GitHub commit.")
                out = dest / name
                if not out.resolve().is_relative_to(snapshot_root):
                    raise ValueError("Repository path escapes scan directory.")
                out.parent.mkdir(parents=True, exist_ok=True)
                try:
                    with out.open("xb") as output:
                        output.write(body)
                except FileExistsError as exc:
                    raise ValueError("Repository file paths collide on this filesystem.") from exc

        downloads = [asyncio.create_task(download(*entry)) for entry in entries]
        try:
            await asyncio.gather(*downloads)
        except BaseException:
            for task in downloads:
                task.cancel()
            await asyncio.gather(*downloads, return_exceptions=True)
            raise
    files, skipped = inventory(dest)
    return files, warnings + skipped, sha
