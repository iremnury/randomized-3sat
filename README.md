# Randomized 3-SAT solvers

How often does a bounded random search miss a satisfying assignment? In 700 trials per budget on 35 satisfiable formulas, increasing the budget from one try to 50 reduced false UNSAT results from **554 to 19**.

| Try limit | False UNSAT | Measured rate | Predicted rate |
| ---: | ---: | ---: | ---: |
| 1 | 554 | 79.14% | 79.92% |
| 10 | 188 | 26.86% | 23.75% |
| 50 | 19 | 2.71% | 1.99% |
| 100 | 0 | 0.00% | 0.29% |

[All nine budgets](results/mc_error_summary.csv) · [Per-formula success estimates](results/lv_probabilities.csv) · [Backtracking results](results/experiment1_summary.csv)

## Three solvers

- **Deterministic backtracking** prunes branches when a fully assigned clause becomes false. It can establish unsatisfiability.
- **Las Vegas** restarts a Schöning random walk until it finds a model. The implementation returns `UNKNOWN` after 10,000 unsuccessful tries.
- **Monte Carlo** stops at the specified budget. Its `UNSAT` output means the search exhausted its tries. A satisfiable formula can still produce that answer, even at the largest tested budget.

## Try the solvers

Python 3.10+ is sufficient for the solver and tests. Each example uses DIMACS CNF. The final integer in the randomized commands is the seed.

```bash
python3 sat.py det examples/unsat.cnf
python3 sat.py lv examples/sat.cnf 42
python3 sat.py mc examples/sat.cnf 10 42
python3 -m unittest -v
```

## Reproduce the full study

[experiments.py](experiments.py) measures the phase transition across 1,400 formulas, estimates single-try success from 2,580 Las Vegas runs, then compares predicted and observed errors in 6,300 Monte Carlo trials on satisfiable inputs and 300 trials on unsatisfiable inputs.

The course benchmark is excluded from Git. Place `answers.csv` and `instances/` in `course-data/`. Install Matplotlib in an active virtual environment. Pick a new output folder to preserve earlier runs, since the script replaces same-named results.

```bash
python3 -m pip install -r requirements.txt
python3 experiments.py --data-dir course-data --output-dir runs/first
```

## Credits

İremnur Yıldız and Yiğit Özel · Boğaziçi University · CMPE 300 · Fall 2026

İremnur implemented the shared random walk, both randomized solvers and Experiments 2 and 3. Yiğit worked on deterministic search and the phase-transition experiment. The small example formulas and unit tests were added after submission.
