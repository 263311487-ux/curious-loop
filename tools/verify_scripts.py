"""Verify the three clean-css examples against their original GitHub files."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import Request, urlopen

from curious.docs_probe import discover, inspect_scripts
from curious.trace import demo


PAGE = Path(__file__).resolve().parents[1] / "scripts.js"
FILES = ("README.md", "package.json")
# In chronological order, with SHA-256 digests in FILES order.
PINS = {
    "68b1de69d59eab1023a7f3925bc5590efda9cebb": (
        "480933c27d5c96300f350c3e8b1ecc91456aacd6d6a538cc03675b17088e34ec",
        "a9273fce009d0058bc84fc034453a15014d1707384cd9897defadbdac7d83413",
    ),
    "a248a15c5e7e73713ebcc5858978d8ef7d1990d7": (
        "480933c27d5c96300f350c3e8b1ecc91456aacd6d6a538cc03675b17088e34ec",
        "5048e25b4bd4a54454743862de4069503acbcc09ea3f2fb0240c1bfa68432084",
    ),
    "1f0692ee48a68404e9c7f2764d95b863a891f17b": (
        "d01cdaa967412cf7b02232083c6e36bf04a46126382188a4d56bbc0a9c9f3e11",
        "92530c40adb9a95b692f4b8c2910e20801131e0b444be7b3e68b020b8af6a91a",
    ),
}


def read_source(directory, revision, name, digest):
    if directory is None:
        url = f"https://api.github.com/repos/clean-css/clean-css/contents/{name}?ref={revision}"
        request = Request(url, headers={"Accept": "application/vnd.github.raw+json"})
        stream = urlopen(request, timeout=30)
    else:
        stream = (directory / revision / name).open("rb")
    with stream:
        data = stream.read(1_048_577)
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch for {revision}/{name}. Keep the original bytes and line endings.")
    return data


def snapshots():
    text = PAGE.read_text(encoding="utf-8")
    marker = "const snapshots = "
    if text.count(marker) != 1:
        raise ValueError("Expected one snapshots array in scripts.js")
    rows, _ = json.JSONDecoder().raw_decode(text.split(marker, 1)[1])
    if not isinstance(rows, list) or len(rows) != len(PINS) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("Expected three snapshot objects in scripts.js")
    return rows


def verify(directory):
    first_readme = None
    replay = demo()
    for i, (row, (revision, digests)) in enumerate(zip(snapshots(), PINS.items(), strict=True)):
        readme, package = (read_source(directory, revision, name, digest)
                           for name, digest in zip(FILES, digests, strict=True))
        if i == 0:
            first_readme = readme
        elif i == 1 and first_readme != readme:
            raise ValueError("The first two README files differ")

        notes, manifest = readme.decode("utf-8"), package.decode("utf-8")
        examples, names = inspect_scripts(notes, manifest)
        release = json.loads(manifest)
        if (row.get("revision") != revision or row.get("version") != release["version"]
                or row.get("names") != names or type(row.get("firstLine")) is not int
                or row.get("commands") != [f"npm run {name}" for name in examples]
                or list(examples.values()) != [row["firstLine"] + n for n in range(len(examples))]):
            raise ValueError(f"Version, script names, commands or line numbers differ at {revision}")

        scripts = release["scripts"]
        if i < 2:
            side = "parent" if i == 0 else "child"
            if replay[side] != dict(commit=revision, version=release["version"],
                                    line=examples["check"], declared="check" in scripts):
                raise ValueError(f"Offline trace differs from the source at {revision}")
            if i == 0:
                old_names = names
            elif (not replay["readme_unchanged"] or replay["script"] != "check"
                  or replay["added_scripts"] != [key for key in names if key not in old_names]):
                raise ValueError("Offline trace differs from the original transition")
        old, new = ("jshint .", None) if i == 0 else (None, "eslint ./lib/ --ext .js")
        if (scripts.get("check"), scripts.get("lint")) != (old, new):
            raise ValueError(f"Unexpected check or lint script at {revision}")
        findings = discover(notes, "README.md", manifest)
        expected = [] if i == 0 else [f"README.md:{examples['check']}"]
        if [finding["source"] for finding in findings] != expected:
            raise ValueError(f"Unexpected missing-script result at {revision}")
        print(f"{revision[:7]}  {release['version']}  npm run check at README.md:{examples['check']}"
              f"  {'missing' if findings else 'declared'}")

    control = notes.replace("npm run check", "npm run lint", 1)
    changed, _ = inspect_scripts(control, manifest)
    if changed.get("lint") != examples["check"] or discover(control, "README.md", manifest):
        raise ValueError("Changing the last example to lint should clear the name mismatch")
    print("Verified six files, the offline trace, identical first two READMEs and the final lint control. No scripts ran.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--directory", type=Path, metavar="ROOT",
                     help="Read ROOT/<full commit SHA>/{README.md,package.json} locally, without network access")
    args = cli.parse_args()
    try:
        verify(args.directory)
    except (OSError, ValueError, KeyError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
