import argparse
import random


def load_cnf_formula(cnf_path):
    formula_clauses = []
    pending_clause = []

    with open(cnf_path, encoding="ascii") as cnf_file:
        for source_line in cnf_file:
            source_line = source_line.strip()
            # skip empty lines and comments
            if not source_line or source_line.startswith("c"):
                continue

            fields = source_line.split()
            # read the variable count
            if fields[0] == "p":
                variable_count, _ = map(int, fields[2:])
                continue

            for signed_literal in map(int, fields):
                # zero ends a clause
                if signed_literal == 0:
                    formula_clauses.append(pending_clause)
                    pending_clause = []
                else:
                    pending_clause.append(signed_literal)

    return variable_count, formula_clauses


def solve_by_backtracking(formula_clauses, variable_count):
    # group clauses by their largest variable number
    clauses_by_final_variable = [[] for _ in range(variable_count + 1)]
    for clause in formula_clauses:
        final_variable = max(map(abs, clause))
        clauses_by_final_variable[final_variable].append(clause)

    # variable numbers start at one
    partial_assignment = [None] * (variable_count + 1)
    visited_nodes = 0

    def extend_assignment(next_variable):
        nonlocal visited_nodes
        visited_nodes += 1
        # stop after the last variable
        if next_variable > variable_count:
            return True

        # try both values
        for candidate_value in (0, 1):
            partial_assignment[next_variable] = candidate_value
            # check clauses that end here
            for clause in clauses_by_final_variable[next_variable]:
                if not any(
                    partial_assignment[abs(literal)] == (literal > 0)
                    for literal in clause
                ):
                    # this value makes the clause false
                    break
            else:
                # move to the next variable
                if extend_assignment(next_variable + 1):
                    return True

        # undo the choice and go back
        partial_assignment[next_variable] = None
        return False

    if extend_assignment(1):
        return "SAT", partial_assignment, visited_nodes
    return "UNSAT", None, visited_nodes


def unsatisfied_clauses(clauses, assignment):
    unsatisfied = []

    for clause in clauses:
        clause_satisfied = False

        for literal in clause:
            # use the variable number as the index
            value = assignment[abs(literal)]

            # one true literal is enough
            if (literal > 0 and value == 1) or (literal < 0 and value == 0):
                clause_satisfied = True
                break

        # keep clauses with no true literal
        if not clause_satisfied:
            unsatisfied.append(clause)

    return unsatisfied


def is_satisfied(clauses, assignment):
    return not unsatisfied_clauses(clauses, assignment)


def schoning_try(clauses, n, rng):
    # start with random values
    assignment = [None] + [rng.randint(0, 1) for _ in range(n)]
    flips = 0

    for _ in range(3 * n):
        unsatisfied = unsatisfied_clauses(clauses, assignment)

        # stop if all clauses are true
        if not unsatisfied:
            return assignment, flips

        # pick a variable from a false clause
        clause = rng.choice(unsatisfied)
        variable = abs(rng.choice(clause))

        # switch between zero and one
        assignment[variable] = 1 - assignment[variable]
        flips += 1

    # check the last flip
    if is_satisfied(clauses, assignment):
        return assignment, flips

    return None, flips


def las_vegas(clauses, n, seed):
    rng = random.Random(seed)
    max_tries = 10_000
    total_flips = 0

    # start fresh on each try
    for tries in range(1, max_tries + 1):
        assignment, flips = schoning_try(clauses, n, rng)
        total_flips += flips

        if assignment is not None:
            return "SAT", assignment, tries, total_flips

    # no solution found within the limit
    return "UNKNOWN", None, max_tries, total_flips


def monte_carlo(clauses, n, t, seed):
    rng = random.Random(seed)
    total_flips = 0

    # try at most t times
    for tries in range(1, t + 1):
        assignment, flips = schoning_try(clauses, n, rng)
        total_flips += flips

        if assignment is not None:
            return "SAT", assignment, tries, total_flips

    # all tries may have missed a solution
    return "UNSAT", None, t, total_flips


def print_randomized_result(result):
    status, assignment, tries, flips = result

    if status == "SAT":
        # skip the unused first slot
        print("SAT", *assignment[1:])
    else:
        print(status)

    print(f"WORK tries={tries} flips={flips}")


def main():
    command_parser = argparse.ArgumentParser(description="Solve a DIMACS 3-CNF formula.")
    # set the inputs for each solver
    solver_modes = command_parser.add_subparsers(dest="mode", required=True)
    solver_modes.add_parser("det").add_argument("file")
    vegas_command = solver_modes.add_parser("lv")
    vegas_command.add_argument("file")
    vegas_command.add_argument("seed", type=int)
    monte_carlo_command = solver_modes.add_parser("mc")
    monte_carlo_command.add_argument("file")
    monte_carlo_command.add_argument("tries", type=int)
    monte_carlo_command.add_argument("seed", type=int)
    options = command_parser.parse_args()
    variable_count, formula_clauses = load_cnf_formula(options.file)

    # run the chosen solver
    if options.mode == "det":
        verdict, model, visited_nodes = solve_by_backtracking(formula_clauses, variable_count)
        if verdict == "SAT":
            print("SAT", *model[1:])
        else:
            print("UNSAT")
        print(f"WORK nodes={visited_nodes}")
    elif options.mode == "lv":
        print_randomized_result(las_vegas(formula_clauses, variable_count, options.seed))
    else:
        print_randomized_result(monte_carlo(formula_clauses, variable_count, options.tries, options.seed))


if __name__ == "__main__":
    main()
