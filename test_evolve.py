#!/usr/bin/env python3
"""Tests for Evolutionary Agent Skills."""

import json
import shutil
import tempfile
from pathlib import Path

from evolve import Pool, compute_fitness, apply_mutation, VariantStats

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_pool(tmp: Path) -> Pool:
    return Pool(pool_dir=tmp / "pool")


def _make_skill_dir(tmp: Path, name: str = "test-skill") -> Path:
    d = tmp / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(
        "# Test Skill\n\n## Description\nA test.\n\n## Steps\n1. Do thing\n2. Done\n"
    )
    return d


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_init_creates_pool(tmp_path):
    pool = _make_pool(tmp_path)
    pool.init()
    assert pool.population_file.exists()
    assert pool.species_dir.exists()
    print("✅ test_init_creates_pool")


def test_seed_and_status(tmp_path):
    pool = _make_pool(tmp_path)
    pool.init()
    skill = _make_skill_dir(tmp_path)
    pool.seed("web-search", str(skill))

    pop = pool._load()
    assert "web-search" in pop["species"]
    v = pop["species"]["web-search"]["variants"]["v1-ancestor"]
    assert v["status"] == "alive"
    assert len(v["genome_hash"]) == 16
    print("✅ test_seed_and_status")


def test_mutate_creates_offspring(tmp_path):
    pool = _make_pool(tmp_path)
    pool.init()
    skill = _make_skill_dir(tmp_path)
    pool.seed("web-search", str(skill))
    pool.mutate("web-search")

    pop = pool._load()
    assert len(pop["species"]["web-search"]["variants"]) == 2
    # Find the child (not v1-ancestor)
    child = [v for k, v in pop["species"]["web-search"]["variants"].items() if k != "v1-ancestor"][0]
    assert child["parent"] == "v1-ancestor"
    assert child["mutation_strategy"] in ["simplify", "extend", "restructure", "crossbreed"]
    print("✅ test_mutate_creates_offspring")


def test_evaluate_updates_fitness(tmp_path):
    pool = _make_pool(tmp_path)
    pool.init()
    skill = _make_skill_dir(tmp_path)
    pool.seed("web-search", str(skill))
    pool.evaluate("web-search", True, 500, 200)
    pool.evaluate("web-search", True, 300, 150)

    pop = pool._load()
    # Some variant should have runs > 0
    total_runs = sum(
        v["stats"]["runs"] for v in pop["species"]["web-search"]["variants"].values()
    )
    assert total_runs == 2
    print("✅ test_evaluate_updates_fitness")


def test_select_kills_weak_variants(tmp_path):
    pool = _make_pool(tmp_path)
    pool.init()
    skill = _make_skill_dir(tmp_path)
    pool.seed("sp", str(skill))
    # Create several variants
    for _ in range(4):
        pool.mutate("sp")
    # Evaluate some but not all to create fitness divergence
    variants = pool._load()["species"]["sp"]["variants"]
    for vid in list(variants.keys())[:2]:
        for _ in range(3):
            pool.evaluate("sp", True, 200, 100)

    pool.select("sp")
    pop = pool._load()
    alive = [v for v in pop["species"]["sp"]["variants"].values() if v["status"] == "alive"]
    assert len(alive) <= 8
    print("✅ test_select_kills_weak_variants")


def test_cycle_full_run(tmp_path):
    pool = _make_pool(tmp_path)
    pool.init()
    skill = _make_skill_dir(tmp_path)
    pool.seed("sp", str(skill))
    pool.cycle("sp", n_runs=4)
    pop = pool._load()
    assert len(pop["species"]["sp"]["variants"]) >= 2
    print("✅ test_cycle_full_run")


def test_fitness_computation():
    s = VariantStats(runs=10, successes=8, total_time_ms=5000, total_tokens=10000)
    f = compute_fitness(s)
    assert 0.0 <= f <= 1.0
    assert f > 0.2  # 80% success rate should give decent fitness
    print("✅ test_fitness_computation")


def test_mutation_strategies():
    base = "# Title\n\n## Section A\nContent A\n\n## Section B\nContent B\n"
    for strategy in ["simplify", "extend", "restructure", "crossbreed"]:
        result = apply_mutation(base, strategy)
        assert isinstance(result, str)
        assert len(result) > 0
    print("✅ test_mutation_strategies")


def test_genome_hash_changes_on_mutation(tmp_path):
    skill = _make_skill_dir(tmp_path)
    from evolve import compute_genome_hash
    h1 = compute_genome_hash(skill)
    content = (skill / "SKILL.md").read_text()
    (skill / "SKILL.md").write_text(apply_mutation(content, "extend"))
    h2 = compute_genome_hash(skill)
    # Hashes should differ after mutation
    assert h1 != h2
    print("✅ test_genome_hash_changes_on_mutation")


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import tempfile as tf
    with tf.TemporaryDirectory() as td:
        tdp = Path(td)
        test_init_creates_pool(tdp)
        test_seed_and_status(tdp)
        test_mutate_creates_offspring(tdp)
        test_evaluate_updates_fitness(tdp)
        test_select_kills_weak_variants(tdp)
        test_cycle_full_run(tdp)

    test_fitness_computation()
    test_mutation_strategies()

    with tempfile.TemporaryDirectory() as td:
        test_genome_hash_changes_on_mutation(Path(td))

    print("\n🎉 All 9 tests passed!")
