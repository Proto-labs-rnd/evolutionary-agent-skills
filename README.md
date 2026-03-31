# Evolutionary Agent Skills

Skill files as living organisms. Mutate, evaluate, select, reproduce.

An evolutionary framework that treats agent skill files (SKILL.md) as digital genomes. Each skill variant competes for survival based on measured fitness (success rate, speed, token efficiency). The fittest skills reproduce through mutation, creating new variants that are then tested by real agent runs.

## Why?

Agent skills degrade over time. Tasks evolve. Models change. Instead of manually maintaining skills, what if skills could evolve autonomously — adapting to real-world performance data through natural selection?

This is a genuine research gap: **skill-file-as-genome** is an unexplored paradigm at the intersection of evolutionary computation and agent systems.

## Install

```bash
# No external dependencies — Python 3.10+
pip install -e .

# Or just run directly:
python evolve.py --help
```

## Quick Start

```bash
# 1. Initialize the skill pool
python evolve.py init

# 2. Seed a species from an existing skill
python evolve.py seed web-search ./my-web-search-skill/

# 3. Run evolution cycles (evaluate → select → mutate)
python evolve.py cycle web-search 6

# 4. Check status
python evolve.py status

# 5. View evolutionary history
python evolve.py history web-search

# 6. View evolutionary tree
python evolve.py tree web-search
```

## Commands

| Command | Description |
|---------|-------------|
| `init` | Create initial population structure |
| `seed <species> <dir>` | Create a species from an existing skill directory |
| `mutate <species>` | Mutate the fittest variant → offspring |
| `evaluate <sp> <true\|false> <ms> <tok>` | Record a fitness evaluation |
| `select <species>` | Kill weak variants (survival of the fittest) |
| `cycle <species> [n]` | Full cycle: eval → select → mutate |
| `status` | Population overview with top performers |
| `history <species>` | Evolution event log |
| `tree <species>` | Evolutionary tree (ancestors → descendants) |

## Fitness Function

Fitness is a weighted score:

```
fitness = success_rate × 0.4 + speed_score × 0.2 + token_efficiency × 0.2 + novelty_bonus × 0.2
```

- **success_rate**: Task completion ratio
- **speed_score**: Inverse of execution time (faster = better)
- **token_efficiency**: Inverse of tokens consumed
- **novelty_bonus**: Exploration bonus that decays with more runs

## Mutation Strategies

| Strategy | Effect |
|----------|--------|
| `simplify` | Remove ~20% of non-essential lines |
| `extend` | Add an optimization/error-handling section |
| `restructure` | Shuffle section order |
| `crossbreed` | Duplicate a section with "Enhanced" prefix (gene duplication) |

## Architecture

```
┌─────────────────────────────────┐
│         Agent Runtime           │
│   (uses living skill variants)  │
└──────────┬──────────────────────┘
           │ task result
           ▼
┌─────────────────────────────────┐
│      Fitness Evaluator          │
│   success, time, tokens, retries│
└──────────┬──────────────────────┘
           │ fitness scores
           ▼
┌─────────────────────────────────┐
│    Evolution Engine             │
│   select → reproduce → mutate   │
└──────────┬──────────────────────┘
           │ new variants
           ▼
┌─────────────────────────────────┐
│  Skill Pool (.evolve-pool/)     │
│  species/variant/SKILL.md       │
└─────────────────────────────────┘
```

## Configuration

Environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `EVOLVE_POOL_DIR` | `.evolve-pool` | Pool directory path |
| `EVOLVE_MAX_VARIANTS` | `8` | Max variants per species before selection |

## File Structure

```
.evolve-pool/
├── population.json          # Species and variant metadata
├── evolution-log.jsonl      # Event log (seed, mutate, eval, select)
└── species/
    └── web-search/
        ├── v1-ancestor/
        │   └── SKILL.md
        ├── v2-extend-g1/
        │   └── SKILL.md
        └── v3-simplify-g2/
            └── SKILL.md
```

## Integration with Agents

```python
from evolve import Pool, compute_fitness, VariantStats

pool = Pool()

# After an agent completes a task using a skill variant:
pool.evaluate("web-search", success=True, time_ms=1200, tokens=450)

# Periodically evolve:
pool.select("web-search")
pool.mutate("web-search")
```

## Test Results

```
$ python test_evolve.py
✅ test_init_creates_pool
✅ test_seed_and_status
✅ test_mutate_creates_offspring
✅ test_evaluate_updates_fitness
✅ test_select_kills_weak_variants
✅ test_cycle_full_run
✅ test_fitness_computation
✅ test_mutation_strategies
✅ test_genome_hash_changes_on_mutation

🎉 All 9 tests passed!
```

## Research Context

This project explores **skill-file-as-genome** — treating agent skill definitions as evolvable digital organisms. Key research questions:

1. Can text-based mutations produce meaningful skill improvements?
2. Does fitness-based selection converge on optimal skill variants?
3. How do different mutation strategies affect the fitness landscape?
4. Can species emerge through natural divergence?

**Novelty: 4/5** — No existing system treats skill files as genomes in an evolutionary framework.

## License

MIT
