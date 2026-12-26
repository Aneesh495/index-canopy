# Index Canopy

A local SEO workbench for sites you own or have permission to audit. The crawler records the policy decision before each HTTP attempt. Use a versioned configuration with explicit origins and a UTC window. See the tests for an example.

```sh
uv sync --locked
uv run python -m unittest discover -s tests
uv run canopy config.json --authorized
```
