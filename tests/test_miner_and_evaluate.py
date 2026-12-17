"""Tests for semrbac/miner and semrbac/evaluate (no model downloads)."""

import numpy as np
import pandas as pd
import pytest

from semrbac.evaluate.checks import holder_counts, role_checks
from semrbac.evaluate.report import evaluate_roles, ground_truth_roles, user_permissions
from semrbac.miner import embeddings, metric_module, modified, modified_no_delta, unmodified
from semrbac.miner.common import (calculate_role_cohesion, cluster_permissions, create_reconstructed_upa,
                                  fast_miner, load_data, perform_jaccard_mapping)
from semrbac.miner.noclust import semantic_role_miner_noclust

R = frozenset

# Two "true" roles: A={a,b} held by u1,u2,u3 and B={c,d} held by u3,u4.
UPA = {"u1": {"a", "b"}, "u2": {"a", "b"}, "u3": {"a", "b", "c", "d"}, "u4": {"c", "d"}}
VECTORS = {"a": np.array([1.0, 0.0]), "b": np.array([1.0, 0.1]),
           "c": np.array([0.0, 1.0]), "d": np.array([0.1, 1.0])}
UPA_DF = pd.DataFrame([[1 if p in UPA[u] else 0 for p in "abcd"] for u in UPA], index=list(UPA), columns=list("abcd"))
GROUND_TRUTH = pd.DataFrame({"Role": ["A", "A", "B", "B"], "Permission": ["a", "b", "c", "d"]})


@pytest.fixture
def csv_files(tmp_path):
    """The two CSVs in the released column layout."""
    perms = tmp_path / "perms.csv"
    perms.write_text("role,permission(action),description\n"
                     "Mail,a,read mail messages\nMail,b,send mail messages\n"
                     "Users,c,reset user password\nUsers,d,create user account\n", encoding="utf-8")
    users = tmp_path / "users.csv"
    users.write_text('UserPrincipalName,DirectoryRoles\nu1,Mail\nu2,Mail\nu3,"Mail, Users"\nu4,Users\nu5,\n',
                     encoding="utf-8")
    return str(perms), str(users)


# --- Phase 0 ------------------------------------------------------------------------

def test_load_data_builds_the_binary_upa(csv_files):
    perm_assign_df, PD, UPA_built = load_data(*csv_files)
    assert UPA_built.shape == (4, 4)                     # u5 has no role and drops out in the merge
    assert UPA_built.loc["u3"].tolist() == [1, 1, 1, 1]
    assert list(PD.columns) == ["Permission", "description"] and len(PD) == 4
    assert {"Role", "Permission", "description"} <= set(perm_assign_df.columns)


# --- mining functions ---------------------------------------------------------------

def test_fast_miner_candidates():
    assert {R("ab"), R("cd"), R("abcd")} <= fast_miner(UPA)


@pytest.mark.parametrize("delta_approx_rmp", [
    lambda upa: modified.delta_approx_rmp(upa, 0.0, permission_vectors=VECTORS),
    lambda upa: unmodified.delta_approx_rmp(upa, 0.0),
], ids=["modified", "unmodified"])
def test_selection_finds_the_two_true_roles(delta_approx_rmp):
    assert set(delta_approx_rmp(UPA)) == {R("ab"), R("cd")}


def test_no_delta_variant_stops_at_one_new_pair():
    upa = dict(UPA, u5={"e"})                            # role {e} would add only 1 pair
    roles = modified_no_delta.delta_approx_rmp(upa, permission_vectors=VECTORS)
    assert R("e") not in roles and {R("ab"), R("cd")} <= set(roles)


def test_delta_stops_early():
    assert unmodified.delta_approx_rmp(UPA, 0.5) == [R("ab")]


def test_cluster_permissions_is_seeded():
    clusters = cluster_permissions(VECTORS, 2)
    assert sorted(map(sorted, clusters)) == [["a", "b"], ["c", "d"]]


@pytest.mark.parametrize("metric", ["modified", "unmodified", "modified_no_delta"])
def test_full_miner_with_tfidf(csv_files, metric):
    embeddings.use("tfidf")
    _, PD, UPA_built = load_data(*csv_files)
    module = metric_module(metric)
    kwargs = {} if metric == "modified_no_delta" else {"deltal": 0.0}
    for function in (module.semantic_role_miner, module.semantic_role_miner_global):
        roles = function(UPA_built, PD, num_clusters=2, **kwargs)
        recon = create_reconstructed_upa(UPA_built, roles)
        assert recon.sum().sum() == UPA_built.sum().sum()   # 100% coverage
    roles = semantic_role_miner_noclust(UPA_built, PD, metric, deltal=0.0)
    assert create_reconstructed_upa(UPA_built, roles).sum().sum() == UPA_built.sum().sum()


def test_noclust_candidates_can_span_clusters(monkeypatch):
    """Global mines candidates inside each K-Means cluster, so no candidate mixes clusters;
    noclust mines them from the full UPA, so {a,b,c,d} (held by u3) is a candidate."""
    import semrbac.miner.noclust as noclust
    seen = []
    real = modified.delta_approx_rmp_global

    def spy(upa, candidates, *args, **kwargs):
        seen.append(set(candidates))
        return real(upa, candidates, *args, **kwargs)

    monkeypatch.setattr(modified, "delta_approx_rmp_global", spy)
    monkeypatch.setattr(modified, "generate_permission_vectors", lambda _: VECTORS)
    monkeypatch.setattr(noclust, "generate_permission_vectors", lambda _: VECTORS)
    modified.semantic_role_miner_global(UPA_DF, None, num_clusters=2, deltal=0.0)
    roles = noclust.semantic_role_miner_noclust(UPA_DF, None, "modified", deltal=0.0)
    global_candidates, noclust_candidates = seen
    assert R("abcd") not in global_candidates and R("abcd") in noclust_candidates
    assert set(roles) == {R("ab"), R("cd")}


def test_unknown_metric_and_embedding_raise():
    with pytest.raises(ValueError):
        metric_module("alpha")
    with pytest.raises(ValueError):
        embeddings.use("bert")


# --- evaluation functions -----------------------------------------------------------

def test_reconstructed_upa_never_adds_access():
    recon = create_reconstructed_upa(UPA_DF, [R("ab"), R("abc")])
    assert recon.loc["u1"].tolist() == [1, 1, 0, 0] and recon.loc["u4"].sum() == 0


def test_jaccard_mapping():
    table = perform_jaccard_mapping([R("ab"), R("abc"), R("x")], GROUND_TRUTH)
    assert table["Best GT Match"].tolist() == ["A", "A", "No Match"]
    assert table["Jaccard Score"].tolist() == [1.0, 0.6667, 0.0]
    assert table["Coherence"].tolist() == ["High", "Medium", "Low"]


def test_role_cohesion_gives_single_permission_roles_one():
    avg, scores = calculate_role_cohesion([R("ab"), R("a"), R("ac")], VECTORS, "test")
    assert scores[1] == 1.0 and scores[0] > 0.99 and scores[2] < 0.01
    assert avg == pytest.approx(np.mean(scores))


# --- extra evaluation checks --------------------------------------------------------

def test_evaluate_roles_combines_paper_and_extra_numbers():
    numbers, table, scores = evaluate_roles(UPA_DF, GROUND_TRUTH, [R("ab"), R("cd"), R("a")], VECTORS)
    assert numbers["coverage_pct"] == 100.0 and numbers["jaccard_mean"] == pytest.approx((1 + 1 + 0.5) / 3, abs=1e-4)
    assert numbers["extra"]["checks"]["single_permission_roles"] == 1
    assert numbers["extra"]["cohesion_mean_without_single_permission_roles"] < numbers["cohesion_mean"]
    assert len(table) == len(scores) == 3
    assert "reconstruction" not in numbers["extra"]


def test_ground_truth_scores_itself_perfectly():
    gt = ground_truth_roles(GROUND_TRUTH)
    numbers, _, _ = evaluate_roles(UPA_DF, GROUND_TRUTH, gt, VECTORS)
    assert sorted(map(sorted, gt)) == [["a", "b"], ["c", "d"]]
    assert numbers["coverage_pct"] == 100.0 and numbers["jaccard_mean"] == 1.0


def test_holders_and_checks():
    assert holder_counts(UPA, [R("ab"), R("abc"), R("ae")]) == [3, 1, 0]
    checks = role_checks(UPA, [R("ab"), R("e")])
    assert checks["single_permission_roles"] == 1 and checks["roles_without_holders"] == 1
    assert user_permissions(UPA_DF) == UPA
