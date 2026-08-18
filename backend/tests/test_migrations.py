"""The migration chain itself.

CI applies migrations against real PostgreSQL, but the tests here run against
SQLite with `create_all`, so a broken revision chain reached CI unnoticed once:
a `down_revision` pointed at a filename rather than a revision id, and every
migration run failed with a KeyError. These checks cost nothing and close that
gap without needing a database.
"""

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory


@pytest.fixture(scope="module")
def script() -> ScriptDirectory:
    return ScriptDirectory.from_config(Config("alembic.ini"))


def test_the_chain_resolves_from_head_to_base(script: ScriptDirectory):
    # Alembic raises KeyError here when a down_revision names something that is
    # not a revision id, which is exactly the failure this guards.
    revisions = list(script.iterate_revisions("head", "base"))
    assert revisions, "no migrations found"
    assert revisions[-1].down_revision is None, "the chain must reach a base"


def test_there_is_exactly_one_head(script: ScriptDirectory):
    # Two heads means a branch nobody intended, and `upgrade head` becomes
    # ambiguous.
    assert len(script.get_heads()) == 1


def test_every_revision_is_reachable(script: ScriptDirectory):
    reachable = {rev.revision for rev in script.iterate_revisions("head", "base")}
    everything = {rev.revision for rev in script.walk_revisions()}
    assert everything == reachable, f"orphaned migrations: {everything - reachable}"


def test_every_migration_can_be_undone(script: ScriptDirectory):
    for revision in script.walk_revisions():
        module = revision.module
        assert hasattr(module, "upgrade"), f"{revision.revision} has no upgrade()"
        assert hasattr(module, "downgrade"), f"{revision.revision} has no downgrade()"
