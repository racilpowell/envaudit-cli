# envaudit-cli

Audit a dotenv file against the keys declared in a schema file. Missing and empty required values fail the run; extra keys are warnings unless `--strict` is set.

## Quick start

```sh
python envaudit.py .env examples/required.env
```

Install as a command if you want:

```sh
python -m pip install .
envaudit .env examples/required.env
```

## Flags

| Flag | Effect |
| --- | --- |
| `target` | dotenv file to inspect |
| `schema` | dotenv file whose keys are required |
| `--allow-extra` | ignore target keys absent from the schema |
| `--strict` | promote extra keys to errors |
| `--json` | print a machine-readable report |

`--allow-extra` and `--strict` are mutually exclusive.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | no errors; warnings may be present |
| `1` | missing, empty, invalid, or strict-extra issue |
| `2` | file could not be read |

## Sample

`examples/required.env`:

```dotenv
DATABASE_URL=
REDIS_URL=
SECRET_KEY=
LOG_LEVEL=info
```

`envaudit .env examples/required.env`:

```text
ERROR missing    DATABASE_URL required key is missing
ERROR empty      SECRET_KEY line 3 required value is empty
WARN  extra      DEBUG line 7 key is not in schema
2 error(s), 1 warning(s), 4 key(s) checked
```

The parser accepts `export KEY=value`, blank lines, `#` comments, and single- or double-quoted values. Duplicate keys warn; the last value wins.

## Tests

```sh
python -m unittest discover -s tests
```
