#!/usr/bin/env python3
"""
Evolutionary Agent Skills — Skill files as living organisms.

Treat skill files (SKILL.md) as genomes in an evolutionary system.
Mutate, evaluate, select, and reproduce skill variants over generations.
Each skill directory is a variant; the filesystem is the ecosystem.

Usage:
    evolve init                          Create initial population
    evolve seed <species> <dir>          Create species from existing skill
    evolve mutate <species>              Mutate fittest variant → offspring
    evolve evaluate <sp> <ok> <ms> <tok> Record fitness result
    evolve select <species>              Kill weak variants (survival of fittest)
    evolve cycle <species> [n]           Full cycle: eval → select → mutate
    evolve status                        Population overview
    evolve history <species>             Evolution log
    evolve tree <species>                Evolutionary tree
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import random
import shutil
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

__version__ = "1.0.0"

logger = logging.getLogger("evolve")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

DEFAULT_POOL_DIR = Path(os.getenv("EVOLVE_POOL_DIR", ".evolve-pool"))
MAX_VARIANTS = int(os.getenv("EVOLVE_MAX_VARIANTS", "8"))
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"

FITNESS_WEIGHTS: Dict[str, float] = {
    "success_rate": 0.4,
    "speed_score": 0.2,
    "token_efficiency": 0.2,
    "novelty_bonus": 0.2,
}

MUTATION_STRATEGIES: List[str] = ["simplify", "extend", "restructure", "crossbreed"]

MUTATION_EXTENSIONS: List[str] = [
    "\n## Optimization Note\n- Consider caching results for repeated queries\n",
    "\n## Error Handling Suggestion\n- Add retry logic with exponential backoff\n",
    "\n## Performance Hint\n- Parallelize independent operations where possible\n",
    "\n## Quality Improvement\n- Validate outputs before returning results\n",
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def ts() -> str:
    """UTC ISO-8601 timestamp."""
    return datetime.now(timezone.utc).isoformat()


def ensure_dir(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    return p


# ---------------------------------------------------------------------------
# Data layer
# ---------------------------------------------------------------------------

@dataclass
class VariantStats:
    runs: int = 0
    successes: int = 0
    total_time_ms: int = 0
    total_tokens: int = 0

    @property
    def success_rate(self) -> float:
        return self.successes / self.runs if self.runs else 0.0

    @property
    def avg_time_ms(self) -> float:
        return self.total_time_ms / self.runs if self.runs else 0.0

    @property
    def avg_tokens(self) -> float:
        return self.total_tokens / self.runs if self.runs else 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "runs": self.runs,
            "successes": self.successes,
            "total_time_ms": self.total_time_ms,
            "total_tokens": self.total_tokens,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "VariantStats":
        return cls(
            runs=d.get("runs", 0),
            successes=d.get("successes", 0),
            total_time_ms=d.get("total_time_ms", 0),
            total_tokens=d.get("total_tokens", 0),
        )


@dataclass
class Variant:
    id: str
    status: str = "alive"  # alive | dead
    parent: Optional[str] = None
    genome_hash: str = ""
    mutation_strategy: Optional[str] = None
    born: str = ""
    died: str = ""
    stats: VariantStats = field(default_factory=VariantStats)

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "status": self.status,
            "parent": self.parent,
            "genome_hash": self.genome_hash,
            "born": self.born,
            "mutation_strategy": self.mutation_strategy,
            "stats": self.stats.to_dict(),
        }
        if self.status == "dead":
            d["died"] = self.died
            d["final_fitness"] = compute_fitness(self.stats)
        return d

    @classmethod
    def from_dict(cls, vid: str, d: Dict[str, Any]) -> "Variant":
        return cls(
            id=vid,
            status=d.get("status", "alive"),
            parent=d.get("parent"),
            genome_hash=d.get("genome_hash", ""),
            mutation_strategy=d.get("mutation_strategy"),
            born=d.get("born", ""),
            died=d.get("died", ""),
            stats=VariantStats.from_dict(d.get("stats", {})),
        )


# ---------------------------------------------------------------------------
# Fitness & mutations
# ---------------------------------------------------------------------------

def compute_fitness(stats: VariantStats) -> float:
    """Weighted fitness score in [0, 1]."""
    speed_score = 1.0 - min(stats.avg_time_ms / 5000.0, 1.0)
    token_eff = 1.0 - min(stats.avg_tokens / 2000.0, 1.0)
    novelty_bonus = max(0.0, 1.0 - min(stats.runs / 10.0, 1.0)) * 0.3
    return (
        stats.success_rate * FITNESS_WEIGHTS["success_rate"]
        + speed_score * FITNESS_WEIGHTS["speed_score"]
        + token_eff * FITNESS_WEIGHTS["token_efficiency"]
        + novelty_bonus * FITNESS_WEIGHTS["novelty_bonus"]
    )


def compute_genome_hash(path: Path) -> str:
    """SHA-256 fingerprint of all files in a variant directory."""
    h = hashlib.sha256()
    for f in sorted(path.rglob("*")):
        if f.is_file():
            h.update(f.read_bytes())
    return h.hexdigest()[:16]


def apply_mutation(content: str, strategy: str) -> str:
    """Apply a text-based mutation to SKILL.md content."""
    lines = content.split("\n")

    if strategy == "simplify":
        lines = [
            l for i, l in enumerate(lines)
            if not (
                (not l.strip() or l.strip().startswith("#") or l.strip().startswith("<!--"))
                and random.random() < 0.2
            )
        ]

    elif strategy == "extend":
        lines.append(random.choice(MUTATION_EXTENSIONS))

    elif strategy == "restructure":
        sections: List[List[str]] = []
        cur: List[str] = []
        for line in lines:
            if line.startswith("## ") and cur:
                sections.append(cur)
                cur = [line]
            else:
                cur.append(line)
        if cur:
            sections.append(cur)
        if len(sections) > 1:
            random.shuffle(sections[1:])
        lines = [l for s in sections for l in s]

    elif strategy == "crossbreed":
        starts = [i for i, l in enumerate(lines) if l.startswith("## ")]
        if len(starts) > 1:
            idx = random.choice(starts[:-1])
            end = starts[starts.index(idx) + 1]
            dup = [l.replace("## ", "## Enhanced ") if l.startswith("## ") else l for l in lines[idx:end]]
            lines = lines[:end] + dup + lines[end:]

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Pool (persistence layer)
# ---------------------------------------------------------------------------

class Pool:
    """Manages the skill pool on disk."""

    def __init__(self, pool_dir: Path = DEFAULT_POOL_DIR):
        self.pool_dir = pool_dir
        self.species_dir = pool_dir / "species"
        self.population_file = pool_dir / "population.json"
        self.log_file = pool_dir / "evolution-log.jsonl"

    # -- IO helpers --

    def _load(self) -> Dict[str, Any]:
        if self.population_file.exists():
            return json.loads(self.population_file.read_text(encoding="utf-8"))
        return {"species": {}, "created": ts()}

    def _save(self, pop: Dict[str, Any]) -> None:
        self.population_file.write_text(json.dumps(pop, indent=2), encoding="utf-8")

    def _log(self, event: Dict[str, Any]) -> None:
        event["ts"] = ts()
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(event) + "\n")

    # -- Species / variant helpers --

    def _species_path(self, species: str) -> Path:
        return self.species_dir / species

    def _variant_path(self, species: str, variant_id: str) -> Path:
        return self.species_dir / species / variant_id

    def _get_variants(self, pop: Dict, species: str) -> Dict[str, Variant]:
        raw = pop.get("species", {}).get(species, {}).get("variants", {})
        return {k: Variant.from_dict(k, v) for k, v in raw.items()}

    def _alive(self, variants: Dict[str, Variant]) -> Dict[str, Variant]:
        return {k: v for k, v in variants.items() if v.status == "alive"}

    def _serialize_variants(self, variants: Dict[str, Variant]) -> Dict[str, Any]:
        return {k: v.to_dict() for k, v in variants.items()}

    # -- Commands --

    def init(self) -> None:
        ensure_dir(self.pool_dir)
        ensure_dir(self.species_dir)
        pop = self._load()
        if not pop.get("species"):
            pop["created"] = ts()
        self._save(pop)
        self.log_file.touch()
        print(f"✅ Skill pool initialized at {self.pool_dir}")

    def seed(self, species: str, source_dir: str) -> None:
        source = Path(source_dir)
        if not source.exists():
            logger.error("Source not found: %s", source)
            print(f"❌ Source not found: {source}", file=sys.stderr)
            return

        vdir = ensure_dir(self._variant_path(species, "v1-ancestor"))
        if vdir.exists() and any(vdir.iterdir()):
            shutil.rmtree(vdir)
            ensure_dir(vdir)
        shutil.copytree(source, vdir, dirs_exist_ok=True)

        genome = compute_genome_hash(vdir)
        pop = self._load()
        sp = pop.setdefault("species", {}).setdefault(species, {"variants": {}, "generation": 0, "created": ts()})
        sp["variants"]["v1-ancestor"] = Variant(
            id="v1-ancestor", genome_hash=genome, born=ts()
        ).to_dict()
        sp["generation"] = 1
        self._save(pop)
        self._log({"type": "seed", "species": species, "variant": "v1-ancestor", "genome_hash": genome})
        print(f"🌱 Seeded '{species}' — genome {genome}")

    def mutate(self, species: str) -> None:
        pop = self._load()
        variants = self._get_variants(pop, species)
        alive = self._alive(variants)
        if not alive:
            print(f"❌ No alive variants in '{species}'", file=sys.stderr)
            return

        fittest_id = max(alive, key=lambda k: compute_fitness(alive[k].stats))
        gen = pop["species"][species].get("generation", 1)
        strategy = random.choice(MUTATION_STRATEGIES)
        new_id = f"v{len(variants) + 1}-{strategy}-g{gen}"

        parent_dir = self._variant_path(species, fittest_id)
        child_dir = self._variant_path(species, new_id)
        if child_dir.exists():
            shutil.rmtree(child_dir)
        shutil.copytree(parent_dir, child_dir)

        skill_md = child_dir / "SKILL.md"
        mutated_flag = False
        if skill_md.exists():
            original = skill_md.read_text(encoding="utf-8")
            changed = apply_mutation(original, strategy)
            if changed != original:
                skill_md.write_text(changed, encoding="utf-8")
                mutated_flag = True

        genome = compute_genome_hash(child_dir)
        child = Variant(
            id=new_id, parent=fittest_id, genome_hash=genome,
            born=ts(), mutation_strategy=strategy,
        )
        sp = pop["species"][species]
        sp["variants"][new_id] = child.to_dict()
        sp["generation"] = gen + 1
        self._save(pop)
        self._log({"type": "mutation", "species": species, "parent": fittest_id,
                    "child": new_id, "strategy": strategy, "genome_hash": genome})
        print(f"🧬 {fittest_id} → {new_id} [{strategy}] mutated={'yes' if mutated_flag else 'no'}")

    def evaluate(self, species: str, success: bool, time_ms: int, tokens: int) -> None:
        pop = self._load()
        variants = self._get_variants(pop, species)
        alive = self._alive(variants)
        if not alive:
            print(f"❌ No alive variants", file=sys.stderr)
            return

        weights = [max(1, 10 - v.stats.runs) for v in alive.values()]
        vid = random.choices(list(alive.keys()), weights=weights, k=1)[0]
        v = alive[vid]
        v.stats.runs += 1
        v.stats.successes += int(success)
        v.stats.total_time_ms += time_ms
        v.stats.total_tokens += tokens

        fitness = compute_fitness(v.stats)
        pop["species"][species]["variants"][vid] = v.to_dict()
        self._save(pop)
        self._log({"type": "evaluation", "species": species, "variant": vid,
                    "success": success, "time_ms": time_ms, "tokens": tokens, "fitness": fitness})
        print(f"📊 {vid}: success={success} fitness={fitness:.3f} (runs={v.stats.runs})")

    def select(self, species: str) -> None:
        pop = self._load()
        variants = self._get_variants(pop, species)
        alive = self._alive(variants)
        if len(alive) <= 2:
            print(f"⏭️ Only {len(alive)} variants — nothing to cull")
            return

        scored = sorted(
            [(k, compute_fitness(v.stats)) for k, v in alive.items()],
            key=lambda x: x[1], reverse=True,
        )
        kept = scored[:MAX_VARIANTS]
        killed = scored[MAX_VARIANTS:]

        for vid, _ in killed:
            pop["species"][species]["variants"][vid]["status"] = "dead"
            pop["species"][species]["variants"][vid]["died"] = ts()
        self._save(pop)
        self._log({"type": "selection", "species": species,
                    "kept": [k for k, _ in kept], "killed": [k for k, _ in killed]})
        print(f"🗡️ Kept {len(kept)}, killed {len(killed)}")

    def cycle(self, species: str, n_runs: int = 6) -> None:
        print(f"🔄 Evolution cycle for '{species}' ({n_runs} evals)")
        for _ in range(n_runs):
            self.evaluate(species, random.random() < 0.7, random.randint(200, 3000), random.randint(100, 2000))
        self.select(species)
        pop = self._load()
        alive = self._alive(self._get_variants(pop, species))
        for _ in range(min(2, len(alive))):
            self.mutate(species)
        print("✅ Cycle complete")

    def status(self) -> None:
        pop = self._load()
        print("🧬 Evolutionary Skill Pool — Status")
        print("=" * 50)
        for species, info in pop.get("species", {}).items():
            variants = {k: Variant.from_dict(k, v) for k, v in info.get("variants", {}).items()}
            alive = self._alive(variants)
            print(f"\n  📦 {species}  alive={len(alive)}  gen={info.get('generation', 0)}")
            top = sorted(alive.items(), key=lambda x: compute_fitness(x[1].stats), reverse=True)[:3]
            for vid, v in top:
                print(f"     🏆 {vid}: fitness={compute_fitness(v.stats):.3f} runs={v.stats.runs}")

    def history(self, species: str) -> None:
        if not self.log_file.exists():
            print("No log found"); return
        events = []
        with open(self.log_file, encoding="utf-8") as f:
            for line in f:
                e = json.loads(line.strip())
                if e.get("species") == species:
                    events.append(e)
        if not events:
            print(f"No events for '{species}'"); return
        print(f"📜 History — {species}")
        for e in events[-20:]:
            t = e.get("ts", "")[:19]
            kind = e.get("type", "?")
            if kind == "seed":
                print(f"  {t} 🌱 SEED {e.get('variant')}")
            elif kind == "mutation":
                print(f"  {t} 🧬 MUTATE {e.get('parent')} → {e.get('child')} [{e.get('strategy')}]")
            elif kind == "evaluation":
                print(f"  {t} 📊 EVAL {e.get('variant')} fitness={e.get('fitness', 0):.3f}")
            elif kind == "selection":
                print(f"  {t} 🗡️ SELECT kept={len(e.get('kept', []))} killed={len(e.get('killed', []))}")

    def tree(self, species: str) -> None:
        pop = self._load()
        variants = self._get_variants(pop, species)
        if not variants:
            print(f"❌ Species '{species}' not found"); return
        print(f"🌳 Tree — {species}")
        for vid, v in sorted(variants.items()):
            icon = "🟢" if v.status == "alive" else "💀"
            fit = compute_fitness(v.stats)
            parent = v.parent or "ROOT"
            print(f"  {icon} {vid}  parent={parent} fitness={fit:.3f} strategy={v.mutation_strategy or 'seed'}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="evolve",
        description="Evolutionary Agent Skills — skill files as living organisms",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    p.add_argument("--pool-dir", type=Path, default=DEFAULT_POOL_DIR,
                   help="Path to the skill pool directory (default: .evolve-pool)")
    p.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")

    sub = p.add_subparsers(dest="command")

    sub.add_parser("init", help="Initialize the skill pool")
    sub.add_parser("status", help="Population overview")

    s_seed = sub.add_parser("seed", help="Seed a species from an existing skill dir")
    s_seed.add_argument("species", help="Species name")
    s_seed.add_argument("source_dir", help="Path to skill directory")

    s_mutate = sub.add_parser("mutate", help="Mutate fittest variant")
    s_mutate.add_argument("species", help="Species name")

    s_eval = sub.add_parser("evaluate", help="Record a fitness evaluation")
    s_eval.add_argument("species", help="Species name")
    s_eval.add_argument("success", choices=["true", "false"], help="Task success")
    s_eval.add_argument("time_ms", type=int, help="Execution time in ms")
    s_eval.add_argument("tokens", type=int, help="Tokens consumed")

    s_select = sub.add_parser("select", help="Kill weak variants")
    s_select.add_argument("species", help="Species name")

    s_cycle = sub.add_parser("cycle", help="Full evolution cycle")
    s_cycle.add_argument("species", help="Species name")
    s_cycle.add_argument("n", type=int, nargs="?", default=6, help="Number of evaluations (default: 6)")

    s_hist = sub.add_parser("history", help="Evolution log")
    s_hist.add_argument("species", help="Species name")

    s_tree = sub.add_parser("tree", help="Evolutionary tree")
    s_tree.add_argument("species", help="Species name")

    return p


def main(argv: Optional[List[str]] = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING, format=LOG_FORMAT)

    pool = Pool(pool_dir=args.pool_dir)

    if args.command == "init":
        pool.init()
    elif args.command == "status":
        pool.status()
    elif args.command == "seed":
        pool.seed(args.species, args.source_dir)
    elif args.command == "mutate":
        pool.mutate(args.species)
    elif args.command == "evaluate":
        pool.evaluate(args.species, args.success == "true", args.time_ms, args.tokens)
    elif args.command == "select":
        pool.select(args.species)
    elif args.command == "cycle":
        pool.cycle(args.species, args.n)
    elif args.command == "history":
        pool.history(args.species)
    elif args.command == "tree":
        pool.tree(args.species)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
