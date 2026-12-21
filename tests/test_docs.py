"""Step definitions for tests/features/docs.feature (pytest-bdd)."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from pytest_bdd import given, scenarios, then, when

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import gen_docs  # noqa: E402
from sim import Config  # noqa: E402

DOCS = ROOT / "docs"

scenarios("features/docs.feature")


@pytest.fixture
def ctx():
    return {}


@pytest.fixture(scope="module")
def cfg():
    return Config()


@pytest.fixture(scope="module")
def metric_names(cfg):
    return gen_docs.recorded_metrics(cfg)


@pytest.fixture(scope="module")
def metric_docs():
    return gen_docs.load_metric_docs()


@given("the game configuration")
def game_configuration(cfg, ctx):
    ctx["cfg"] = cfg


@given("the list of indicators recorded by the simulation")
def recorded_indicators(metric_names, ctx):
    ctx["metric_names"] = metric_names


@given("the game server API routes")
def server_api_routes(ctx):
    ctx["routes"] = gen_docs.api_routes()


@given("the repository markdown files")
def repo_markdown_files(ctx):
    r = subprocess.run(
        ["git", "ls-files", "*.md"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    ctx["tracked_md"] = [line for line in r.stdout.splitlines() if line]


@given("the generated reference and feature wiki pages")
def generated_wiki_pages(cfg, metric_names, ctx):
    mkdocs = shutil.which("mkdocs", path=str(Path(sys.executable).parent)) or shutil.which("mkdocs")
    if mkdocs is None:
        pytest.skip("mkdocs is not installed in this environment")
    gen_docs.main(cfg=cfg, names=metric_names)
    ctx["mkdocs"] = mkdocs


@when("mkdocs builds the wiki in strict mode")
def build_wiki_strict(ctx, tmp_path):
    # not -q: in quiet mode mkdocs doesn't count warnings, so --strict would pass broken links
    ctx["build_result"] = subprocess.run(
        [ctx["mkdocs"], "build", "--strict", "-d", str(tmp_path / "site")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env={**os.environ, "NO_MKDOCS_2_WARNING": "1"},
    )


@then("every configured lever has a section on the levers documentation page")
def every_lever_explained(ctx):
    page = (DOCS / "playing" / "levers.md").read_text()
    missing = [k for k in ctx["cfg"].lever_defs if f"### `{k}`" not in page]
    assert not missing, f"levers without a section on docs/playing/levers.md: {missing}"


@then("every recorded indicator matches exactly one entry in metrics metadata")
def every_indicator_described(ctx, metric_docs):
    names = ctx["metric_names"]
    undocumented = [m for m in names if not gen_docs.match_metric(m, metric_docs)]
    ambiguous = [m for m in names if len(gen_docs.match_metric(m, metric_docs)) > 1]
    assert not undocumented, f"indicators missing from data/metrics.yaml: {undocumented}"
    assert not ambiguous, f"indicators matching several entries in data/metrics.yaml: {ambiguous}"


@then("every metrics metadata entry matches at least one recorded indicator")
def every_description_matches(ctx, metric_docs):
    used = {k for m in ctx["metric_names"] for k in gen_docs.match_metric(m, metric_docs)}
    stale = sorted(set(metric_docs) - used)
    assert not stale, f"entries in data/metrics.yaml for indicators that no longer exist: {stale}"


@then("every metrics metadata entry defines group, description, unit, and world fields")
def every_description_has_fields(metric_docs):
    for k, d in metric_docs.items():
        for field in ("group", "description", "unit", "world"):
            assert d.get(field), f"data/metrics.yaml: {k} has no {field}"


@then("every API route appears on the developer API documentation page")
def every_api_route_documented(ctx):
    page = (DOCS / "dev" / "api.md").read_text()
    missing = [
        path for _, path, _ in ctx["routes"]
        if not re.search(rf"(?<![\w/-]){re.escape(path)}(?![\w/-])", page)
    ]
    assert not missing, f"API routes missing from docs/dev/api.md: {missing}"


@then("no tracked markdown file lives outside docs except README.md")
def markdown_files_in_docs(ctx):
    stray = [p for p in ctx["tracked_md"] if p != "README.md" and not p.startswith("docs/")]
    assert not stray, f"tracked markdown files outside docs/: {stray}"


@then("the wiki build succeeds without errors")
def wiki_build_succeeds(ctx):
    r = ctx["build_result"]
    assert r.returncode == 0, r.stdout + r.stderr
