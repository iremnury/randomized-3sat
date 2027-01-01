import unittest
from pathlib import Path

from sat import load_cnf_formula, solve_by_backtracking, las_vegas, monte_carlo


def example(name):
    return load_cnf_formula(Path(__file__).parent / "examples" / name)


class SolverTests(unittest.TestCase):
    def test_models(self):
        n, clauses = example("sat.cnf")
        for result in (solve_by_backtracking(clauses, n), las_vegas(clauses, n, 42),
                       monte_carlo(clauses, n, 10, 42)):
            verdict, model = result[:2]
            self.assertEqual(verdict, "SAT")
            for clause in clauses:
                self.assertTrue(any(model[abs(x)] == (x > 0) for x in clause))

    def test_unsatisfiable(self):
        n, clauses = example("unsat.cnf")
        self.assertEqual(solve_by_backtracking(clauses, n)[:2], ("UNSAT", None))
        self.assertEqual(monte_carlo(clauses, n, 4, 42), ("UNSAT", None, 4, 36))

    def test_reproducibility(self):
        n, clauses = example("sat.cnf")
        for seed in range(20):
            self.assertEqual(las_vegas(clauses, n, seed), las_vegas(clauses, n, seed))


if __name__ == "__main__":
    unittest.main()
