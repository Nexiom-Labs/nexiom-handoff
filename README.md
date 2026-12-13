# Nexiom Handoff

Check whether an agent's receipt matches the request you sent. A research planner might ask a reader to retrieve a particular CSV at a fixed Git commit. The planner can then compare the returned path, challenge and Git blob ID with the expected file before starting an analysis.

This Python library and command-line tool implements the [Nexiom GitHub handoff protocol v0.1](docs/github-handoff-v0.1.md). It runs offline with Python 3.10+ and has no runtime dependencies. It never follows a path embedded in a message, executes an operation or contacts GitHub.

## Try the example

From the project root, run the following commands in order. They print `pending`, `completed` and `blocked`. The two receipts are alternative outcomes of the same synthetic request.

```sh
python -m nexiom_handoff examples/sample-01.request.json
python -m nexiom_handoff examples/sample-01.request.json examples/sample-01.receipt.json --blob-file examples/samples.csv --request-commit 0123456789abcdef0123456789abcdef01234567 --require-completed
python -m nexiom_handoff examples/sample-01.request.json examples/blocked/sample-01.receipt.json
```

To try a failure, replace `examples/samples.csv` in the second command with `README.md`. The blob ID will differ and the command will exit with code 2. The fixture commit is illustrative. The CSV's blob ID is computed from its exact bytes, including line endings.

To install locally, run `python -m pip install .` in a virtual environment. The installed command is `nexiom-handoff`.

## Interpret a result

| State | Meaning | Default exit | With `--require-completed` |
| --- | --- | --- | --- |
| pending | Only the request was supplied | 0 | 1 |
| completed | The receipt reports success and passed the selected checks | 0 | 0 |
| blocked | The receipt gives a reason for stopping | 0 | 1 |
| invalid | Bad input, missing file, mismatch or command error | 2 | 2 |

A missing receipt file explicitly named on the command line is an error. Omit the second argument to check a request on its own.

## Verify evidence

1. Obtain the original request and its introducing commit from a trusted copy of the repository. Pass that commit ID as `--request-commit`.
2. For `read_repository`, supply either `--blob-sha` from that commit or `--blob-file` with the exact Git blob bytes. A working tree may have different line endings.
3. Use `--require-completed` to stop a pipeline when a task is pending or blocked.

Without independent evidence, a matching pair establishes internal consistency only. A challenge can be copied. The validator cannot authenticate an agent, prove that work happened, find the first commit, or enforce branch and filename conventions. Verify those details in your integration.

## Python API

```python
import json
from pathlib import Path
from nexiom_handoff import validate

examples = Path("examples")
request = json.loads((examples / "sample-01.request.json").read_text(encoding="utf-8"))
receipt = json.loads((examples / "sample-01.receipt.json").read_text(encoding="utf-8"))
state = validate(request, receipt, blob_sha="105ae63258275c10c36e144e21cb02b1770a02a1")
assert state == "completed"
```

Pass decoded JSON objects. Invalid messages raise `HandoffError`, a subclass of `ValueError`. The CLI also rejects duplicate keys and non-standard JSON constants. This version expects 40-character lowercase Git SHA-1 IDs. Parties reverse roles in a receipt. A blocked receipt has a nonempty blocker and no result. For operations other than `read_repository`, the library checks the envelope and object types only. Supply your own rules for custom payloads.

## Contributing

Run `python -m unittest discover -v`. Include a synthetic request and a failure case when adding an operation. Keep private messages, credentials and actual research data out of examples and issue reports.

[MIT license](LICENSE)
