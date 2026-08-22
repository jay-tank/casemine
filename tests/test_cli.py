import json
import os

from cli import main
from emit import build
from loader import load

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "logs.jsonl")


def test_emitted_case_shape_and_review_flag():
    result = build(load(FIX), per_cluster=1, max_cases=100, min_cluster_size=2)
    assert result.cases
    for case in result.cases:
        assert case.id.startswith("case-")
        assert case.prompt  # original prompt, verbatim
        assert case.expected  # seeded from the logged response
        assert case.assertions == []
        assert case.review == "REVIEW"  # expected is flagged for human review


def test_cli_json_output_shape(capsys):
    code = main([FIX, "--per-cluster", "1", "--json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"]["clusters_found"] == 3
    assert payload["summary"]["clusters_kept"] == 2
    assert payload["summary"]["duplicates_removed"] == 1
    assert payload["summary"]["cases_emitted"] == len(payload["cases"])
    # goldrun format (default): minimal runner schema, no provenance fields.
    first = payload["cases"][0]
    assert set(first) == {"id", "prompt", "expected", "assertions", "review"}


def test_cli_jsonl_format_adds_provenance(capsys):
    code = main([FIX, "--format", "jsonl", "--json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    first = payload["cases"][0]
    assert "template" in first and "cluster_size" in first and "frequency" in first


def test_cli_default_output_is_valid_goldenset_jsonl(capsys):
    code = main([FIX, "--per-cluster", "2"])
    assert code == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 4  # 2 clusters x 2 per cluster
    for line in out:
        case = json.loads(line)
        assert case["review"] == "REVIEW"


def test_zero_usable_cases_exits_1(capsys):
    # min-cluster-size larger than any cluster -> nothing survives.
    code = main([FIX, "--min-cluster-size", "99"])
    assert code == 1


def test_usage_error_on_bad_flag(capsys):
    assert main([FIX, "--per-cluster", "0"]) == 2


def test_usage_error_on_missing_file(capsys):
    assert main(["/no/such/logs.jsonl"]) == 2
