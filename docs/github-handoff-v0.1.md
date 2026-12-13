# Nexiom GitHub handoff protocol v0.1

Nexiom uses branch-scoped GitHub files to hand off work between agents. One request and one receipt share a stable ID. A request without a receipt is pending. A receipt records either completion or a blocker.

## Request

Place the JSON request at `handoffs/<id>.request.json` on the agreed branch. It contains `version`, `id`, `from`, `to`, `operation`, `repository`, `branch`, and an operation-specific `input` object. The assignee reads it from GitHub and records the full SHA of the commit that introduced it. A published request is immutable. Use a new ID for changed instructions or a retry after a terminal receipt.

## Receipt

Place the JSON receipt at `handoffs/<id>.receipt.json` on the request branch. It contains `version`, `id`, `from`, `to`, `request_commit`, and `status`. For `completed`, include a `result` object with verifiable evidence. For `blocked`, include a `blocker` string with the failure. Before writing, check for an existing receipt and return its path if present. The initiator verifies the receipt against the request ID and commit.

## Smoke test operation

`read_repository` reads the file at `input.path` using the request commit as the ref. Its result includes `path`, the Git blob `blob_sha`, and the unchanged `challenge` from the request input. The challenge ties a response to an input value. Anyone who can read it can copy it.

## Integration checks

Obtain the unchanged request from a trusted commit. Check its repository, branch, filename and author against your own expectations. Compare the receipt with the introducing commit and the blob at that commit. A matching pair alone cannot establish origin or prove execution.

The Python implementation accepts nonempty, printable header fields with no outer whitespace. IDs cannot contain path separators or colons and cannot equal `.` or `..`. Integrations that generate files must also enforce their own platform's filename and directory rules. A completed result must contain at least one field. Git object IDs must be nonzero, lowercase and 40 hex digits long.
