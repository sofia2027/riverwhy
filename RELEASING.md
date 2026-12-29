# Releasing

GitHub sends each release to PyPI. There is no token to store or paste.

1. Set the new version in `pyproject.toml` and `src/riverwhy/__init__.py`, and describe the changes in `CHANGELOG.md`.
2. When gaugelink changes, check that the numbers of its river pieces are the same: `pytest -m network`. If they aren't,
   the tables have to be made again. [tools](tools) says how. Then update the numbers in `benchmarks/README.md`, `README.md`
   and the notebook.
3. Push to `main` and wait for the checks to pass. If the notebook needs the new version, it does not run until the
   release is out, so do the next step right after.
4. On GitHub, open **Releases > Draft a new release**, create the tag `v` plus the version (for example `v0.1.0`), and
   publish it.

PyPI accepts a version number only once, even if that release is deleted later.
