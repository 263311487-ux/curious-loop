# Does the setup guide name a script that exists?

In one fixed snapshot of clean-css, the [setup guide, line 960](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/README.md#L940-L962) suggests `npm run check`. The [root package.json](https://github.com/clean-css/clean-css/blob/1f0692ee48a68404e9c7f2764d95b863a891f17b/package.json#L26-L31) declares four scripts, `browserify`, `bench`, `lint` and `test`. **The name `check` is missing.**

## Reproduce with Python 3.10+

From the Curious Loop checkout, start `python` and paste this block. It downloads only those two files from GitHub into a fresh temporary directory and runs the local CLI twice. No npm installation or upstream command runs.

```python
from pathlib import Path
from subprocess import run
from tempfile import mkdtemp
from urllib.request import Request, urlopen
import sys

rev = "1f0692ee48a68404e9c7f2764d95b863a891f17b"
base = "https://api.github.com/repos/clean-css/clean-css/contents"
folder = Path(mkdtemp(prefix="curious-loop-"))
notes, manifest = folder / "README.md", folder / "package.json"
for path in [notes, manifest]:
    request = Request(f"{base}/{path.name}?ref={rev}",
                      headers={"Accept": "application/vnd.github.raw+json"})
    with urlopen(request, timeout=30) as response:
        path.write_bytes(response.read())

cli = [sys.executable, "-B", "-X", "utf8", "-m", "curious", "run", "--manifest", manifest, "--notes"]
run([*cli, notes], check=True)
control = folder / "control.md"
control.write_bytes(notes.read_bytes().replace(b"npm run check", b"npm run lint", 1))
run([*cli, control], check=True)
print(folder)
```

| Input | Expected result |
| --- | --- |
| Original README | `README.md:960` · `No exact match for check among 4 declared scripts.` |
| Control copy with one script name changed | `No new leads from these inputs.` |

The control isolates the name match. It says nothing about whether the commands would work or perform equivalent checks. This finding applies only to the linked snapshot.

**A question for a reviewer** — The guide mentions JSHint while `lint` invokes ESLint on `./lib/`. Which files and rules did the guide intend to cover? Check that scope before suggesting an edit.
