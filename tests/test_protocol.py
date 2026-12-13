"""Exercise the public v0.1 validator with synthetic handoffs."""

import unittest

from nexiom_handoff import HandoffError, validate


COMMIT = "0123456789abcdef" * 2 + "01234567"
BLOB = "abcdef0123456789" * 2 + "abcdef01"


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.request = {
            "version": "0.1",
            "id": "example-01",
            "from": "planner",
            "to": "reader",
            "operation": "read_repository",
            "repository": "example/project",
            "branch": "main",
            "input": {"path": "docs/start.md", "challenge": "echo-me"},
        }
        self.receipt = {
            "version": "0.1",
            "id": "example-01",
            "from": "reader",
            "to": "planner",
            "request_commit": COMMIT,
            "status": "completed",
            "result": {
                "path": "docs/start.md",
                "challenge": "echo-me",
                "blob_sha": BLOB,
            },
        }

    def test_pending_requires_a_valid_request(self):
        self.assertEqual(validate(self.request), "pending")
        for field in self.request:
            with self.subTest(missing=field), self.assertRaises(HandoffError):
                partial = self.request.copy()
                del partial[field]
                validate(partial)

    def test_completed_with_and_without_external_evidence(self):
        self.assertEqual(validate(self.request, self.receipt), "completed")
        self.assertEqual(
            validate(self.request, self.receipt, request_commit=COMMIT, blob_sha=BLOB),
            "completed",
        )

    def test_blocked_requires_an_explanation_and_no_result(self):
        blocked = dict(self.receipt, status="blocked", blocker="File unavailable")
        with self.assertRaises(HandoffError):
            validate(self.request, blocked)
        del blocked["result"]
        self.assertEqual(validate(self.request, blocked, request_commit=COMMIT), "blocked")
        with self.assertRaises(HandoffError):
            validate(self.request, blocked, request_commit=BLOB)
        for reason in ("", "   ", 1, None):
            with self.subTest(reason=reason), self.assertRaises(HandoffError):
                validate(self.request, dict(blocked, blocker=reason))
        del blocked["blocker"]
        with self.assertRaises(HandoffError):
            validate(self.request, blocked)

    def test_other_operations_can_define_their_own_payloads(self):
        request = dict(self.request, operation="count_rows", input={"table": "demo"})
        receipt = dict(self.receipt, result={"rows": 5})
        self.assertEqual(validate(request, receipt), "completed")
        with self.assertRaises(HandoffError):
            validate(request, dict(receipt, result=[5]))
        with self.assertRaises(HandoffError):
            validate(dict(request, input="demo"))

    def test_request_and_receipt_must_be_objects(self):
        for value in ([], 0, "", True):
            with self.subTest(request=value), self.assertRaises(HandoffError):
                validate(value)
            with self.subTest(receipt=value), self.assertRaises(HandoffError):
                validate(self.request, value)

    def test_required_text_fields(self):
        for field in ("id", "from", "to", "operation", "repository", "branch"):
            for value in ("", "   ", None, 1):
                with self.subTest(field=field, value=value), self.assertRaises(HandoffError):
                    validate({**self.request, field: value})

    def test_rejects_unsupported_version_even_if_both_match(self):
        for version in ("0.2", 0.1, None):
            with self.subTest(version=version), self.assertRaises(HandoffError):
                validate(dict(self.request, version=version), dict(self.receipt, version=version))

    def test_completed_receipt_requires_all_fields(self):
        for field in self.receipt:
            with self.subTest(missing=field), self.assertRaises(HandoffError):
                partial = self.receipt.copy()
                del partial[field]
                validate(self.request, partial)
        with self.assertRaises(HandoffError):
            validate(self.request, dict(self.receipt, blocker="File unavailable"))

    def test_receipt_corresponds_to_request_and_reverses_roles(self):
        changes = {
            "id": "example-02",
            "from": "planner",
            "to": "reader",
            "version": "0.2",
            "status": "pending",
        }
        for field, value in changes.items():
            with self.subTest(field=field), self.assertRaises(HandoffError):
                validate(self.request, {**self.receipt, field: value})

    def test_read_request_requires_path_and_challenge_even_while_pending(self):
        for field in ("path", "challenge"):
            payload = self.request["input"].copy()
            del payload[field]
            with self.subTest(missing=field), self.assertRaises(HandoffError):
                validate(dict(self.request, input=payload))
            for value in ("", None, 1):
                with self.subTest(field=field, value=value), self.assertRaises(HandoffError):
                    validate(dict(self.request, input={**payload, field: value}))

    def test_read_result_must_include_blob_and_echo_input_exactly(self):
        changes = {"path": "docs/Start.md", "challenge": "Echo-me", "blob_sha": None}
        for field, value in changes.items():
            result = self.receipt["result"].copy()
            del result[field]
            with self.subTest(missing=field), self.assertRaises(HandoffError):
                validate(self.request, dict(self.receipt, result=result))
            result[field] = value
            with self.subTest(changed=field), self.assertRaises(HandoffError):
                validate(self.request, dict(self.receipt, result=result))

    def test_git_ids_must_be_full_lowercase_hex(self):
        for value in (COMMIT[:39], COMMIT + "0", "g" * 40, COMMIT.upper(), 123, None, "0" * 40):
            with self.subTest(commit=value), self.assertRaises(HandoffError):
                validate(self.request, dict(self.receipt, request_commit=value))
            with self.subTest(blob=value), self.assertRaises(HandoffError):
                result = dict(self.receipt["result"], blob_sha=value)
                validate(self.request, dict(self.receipt, result=result))

    def test_ambiguous_headers_and_empty_evidence(self):
        for key, value in (("id", "../bad"), ("id", r"..\bad"), ("id", ".."),
                           ("operation", "read_repository "), ("operation", "read\nrepository")):
            with self.subTest(key=key, value=value), self.assertRaises(HandoffError):
                validate(dict(self.request, **{key: value}))
        with self.assertRaises(HandoffError):
            validate(dict(self.request, operation="count_rows"), dict(self.receipt, result={}))

    def test_external_checks_are_independent(self):
        for evidence in ({"request_commit": BLOB}, {"blob_sha": COMMIT}):
            with self.subTest(evidence=evidence), self.assertRaises(HandoffError):
                validate(self.request, self.receipt, **evidence)


if __name__ == "__main__":
    unittest.main()
