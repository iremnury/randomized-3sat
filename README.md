# Backtracking and randomized search for 3-SAT

We compared three ways to solve a Boolean formula with three literals per clause. Our central question was how often a randomized solver misses a solution when we limit the number of times it can restart.

On the same 35 satisfiable formulas, raising the limit from one try to 50 reduced the number of missed solutions from **554 to 19 in 700 runs**. We used exact search to establish which formulas had solutions, then measured how much work the randomized solvers needed to find them.

## How the solvers differ

All three solvers in [sat.py](sat.py) read DIMACS CNF files. The two randomized modes share a Schöning random walk. Each try starts from a random assignment and makes up to 3n flips. At each step, the solver picks an unsatisfied clause and flips one of its variables at random.

| Mode | Search strategy | What the output means |
| --- | --- | --- |
| `det` | Backtracking prunes a branch as soon as a fully assigned clause becomes false. | Exhausting the search proves `UNSAT`. |
| `lv` | Las Vegas repeats the walk until it finds a model or reaches 10,000 tries. | An exhausted budget returns `UNKNOWN`. |
| `mc` | Monte Carlo stops after a user-defined number of tries. | An exhausted budget returns `UNSAT`, which can be a false negative. |

## Three experiments

**1. Where does exact search become expensive?** We ran backtracking on [1,400 formulas](results/experiment1_summary.csv) across four variable counts and seven clause densities. For 30 variables, the median search grew from 3,036 nodes at density 3.0 to 42,697.5 at 4.5, then fell to 18,166.5 at 6.0. The densest formulas were easier to prune than those near the transition.

**2. How likely is a single walk to succeed?** We ran Las Vegas with 20 seeds on each of 129 satisfiable formulas. Across 2,580 runs, every search found a model within the cap. We estimated [each formula’s success probability](results/lv_probabilities.csv) as the reciprocal of its mean number of tries.

**3. How does the restart budget affect errors?** For a formula with estimated success probability `p`, the predicted chance of missing every solution in `t` independent tries is `(1 - p)^t`. We averaged those predictions across 35 satisfiable formulas with 20 variables and density 4.26, then compared them with 6,300 Monte Carlo runs.

| Try limit | False UNSAT results out of 700 | Measured error | Predicted error |
| ---: | ---: | ---: | ---: |
| 1 | 554 | 79.14% | 79.92% |
| 10 | 188 | 26.86% | 23.75% |
| 50 | 19 | 2.71% | 1.99% |
| 100 | 0 | 0.00% | 0.29% |

[Results for all nine budgets](results/mc_error_summary.csv) show the trade-off between search effort and missed solutions. We observed no misses at 100 tries, but a finite budget still leaves some chance of error. In a separate check on 15 unsatisfiable formulas, all 300 runs exhausted the full 100 tries.

## Try the solvers

The included examples and tests run with Python 3.10+ and the standard library. The last integer in each randomized command is the seed.

```bash
python3 sat.py det examples/unsat.cnf
python3 sat.py lv examples/sat.cnf 42
python3 sat.py mc examples/sat.cnf 10 42
python3 -m unittest -v
```

The first formula is unsatisfiable. Both randomized commands should return a satisfying assignment for the second formula. The `WORK` line reports visited nodes for backtracking or tries and flips for random walks.

## Reproduce the full study

The course benchmark is excluded from Git. Place `answers.csv` and `instances/` under `course-data/`. Run [experiments.py](experiments.py) in a virtual environment, choosing a fresh output directory each time to preserve previous runs.

```bash
python3 -m pip install -r requirements.txt
python3 experiments.py --data-dir course-data --output-dir runs/first
```

## Credits

İremnur Yıldız and Yiğit Özel · Boğaziçi University · CMPE 300 · Fall 2026

We collaborated on the solver implementations, validation and analysis of all three experiments.
