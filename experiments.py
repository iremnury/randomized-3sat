import argparse
import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean, median, stdev

from sat import las_vegas, load_cnf_formula, monte_carlo, solve_by_backtracking


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR
OUTPUT_DIR = BASE_DIR
PHASE_VARIABLE_COUNTS = (10, 15, 20, 30)
PHASE_DENSITIES = ("3.0", "3.5", "4.0", "4.26", "4.5", "5.0", "6.0")
LV_ALPHAS = ("3.0", "4.0", "4.26")
# use different seeds for each solver
LV_SEEDS = tuple(range(1, 21))
MC_SEEDS = tuple(range(1001, 1021))
MC_T_VALUES = (1, 2, 5, 10, 20, 30, 50, 70, 100)


def write_result_csv(result_filename, records):
    with open(OUTPUT_DIR / result_filename, "w", newline="") as csv_file:
        # use the first row for column names
        result_writer = csv.DictWriter(csv_file, fieldnames=list(records[0]))
        result_writer.writeheader()
        result_writer.writerows(records)


def collect_phase_transition_runs():
    backtracking_runs = []
    for variable_count in PHASE_VARIABLE_COUNTS:
        for density in PHASE_DENSITIES:
            # find files with this size and density
            formula_paths = sorted(
                (DATA_DIR / "instances").glob(f"n{variable_count}_a{density}_*.cnf")
            )
            for formula_path in formula_paths:
                declared_count, formula_clauses = load_cnf_formula(formula_path)
                verdict, _, visited_nodes = solve_by_backtracking(formula_clauses, declared_count)
                # save the answer and node count
                backtracking_runs.append(dict(
                    file=formula_path.name, n=variable_count, alpha=density,
                    status=verdict, nodes=visited_nodes,
                ))
        print(f"Experiment 1: n={variable_count} completed", flush=True)

    write_result_csv("det_runs.csv", backtracking_runs)
    return backtracking_runs


def save_phase_transition_plots(backtracking_runs):
    import matplotlib.pyplot as plt

    # group runs by size and density
    runs_by_setting = defaultdict(list)
    for run in backtracking_runs:
        runs_by_setting[run["n"], run["alpha"]].append(run)

    phase_summary = []
    for (variable_count, density), setting_runs in runs_by_setting.items():
        # count formulas with a solution
        satisfiable_count = sum(run["status"] == "SAT" for run in setting_runs)
        phase_summary.append(dict(
            n=variable_count, alpha=density, formulas=len(setting_runs),
            sat=satisfiable_count, sat_fraction=satisfiable_count / len(setting_runs),
            median_nodes=median(run["nodes"] for run in setting_runs),
        ))
    write_result_csv("experiment1_summary.csv", phase_summary)

    for metric, y_label, plot_filename in (
        ("sat_fraction", "Satisfiable fraction", "experiment1_sat_fraction.pdf"),
        ("median_nodes", "Median search nodes (log scale)", "experiment1_median_nodes.pdf"),
    ):
        figure, axes = plt.subplots(figsize=(6.3, 2.55), layout="constrained")
        # draw one line per size
        for variable_count, marker in zip(PHASE_VARIABLE_COUNTS, ("o", "s", "^", "D")):
            axes.plot(
                [float(density) for density in PHASE_DENSITIES],
                [point[metric] for point in phase_summary if point["n"] == variable_count],
                marker=marker, markersize=4, label=f"$n={variable_count}$",
            )
        axes.set_xlabel(r"Nominal clause density $\alpha$")
        axes.set_ylabel(y_label)
        axes.set_xticks([float(density) for density in PHASE_DENSITIES], PHASE_DENSITIES)
        axes.grid(axis="y", alpha=0.23)
        if metric == "sat_fraction":
            axes.set_ylim(0, 1.06)
            axes.set_yticks([0, 0.25, 0.5, 0.75, 1])
            # mark the halfway point
            axes.axhline(0.5, color="0.5", linestyle=":", linewidth=1)
            axes.legend(loc="upper right", ncol=2, fontsize=8)
        else:
            # node counts can vary a lot
            axes.set_yscale("log")
            axes.legend(loc="center right", bbox_to_anchor=(1, 0.73), ncol=2, fontsize=8)
        figure.savefig(OUTPUT_DIR / plot_filename)
        plt.close(figure)


def select_instances(n, alpha, answer):
    prefix = f"n{n}_a{alpha}_"
    selected = []

    with open(DATA_DIR / "answers.csv", newline="") as file:
        for row in csv.DictReader(file):
            # match the size and density and answer
            if row["file"].startswith(prefix) and row["answer"] == answer:
                selected.append(DATA_DIR / "instances" / row["file"])

    return sorted(selected)


def run_experiment2():
    rows = []

    for alpha in LV_ALPHAS:
        # use only formulas with a solution
        formulas = select_instances(20, alpha, "SAT")

        for path in formulas:
            n, clauses = load_cnf_formula(path)

            # run once per seed
            for seed in LV_SEEDS:
                status, _, tries, flips = las_vegas(
                    clauses, n, seed
                )

                rows.append({
                    "file": path.name,
                    "n": n,
                    "alpha": alpha,
                    "seed": seed,
                    "status": status,
                    "tries": tries,
                    "flips": flips,
                })

        completed = len(formulas) * len(LV_SEEDS)
        print(f"alpha={alpha}: {completed} runs completed", flush=True)

    output_path = OUTPUT_DIR / "lv_runs.csv"

    with open(output_path, "w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "file", "n", "alpha", "seed", "status", "tries", "flips"
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    # count runs that found no solution
    unknown_count = sum(row["status"] == "UNKNOWN" for row in rows)

    print(f"Total runs: {len(rows)}")
    print(f"UNKNOWN runs: {unknown_count}")
    print(f"Saved: {output_path.name}")
    return rows


def write_vegas_work_tables(backtracking_runs, vegas_runs):
    # keep node counts for satisfiable formulas
    sat_nodes_by_formula = {
        run["file"]: run["nodes"] for run in backtracking_runs if run["status"] == "SAT"
    }
    vegas_runs_by_density = defaultdict(list)
    for run in vegas_runs:
        vegas_runs_by_density[run["alpha"]].append(run)

    vegas_statistics = []
    paired_statistics = []
    for density in LV_ALPHAS:
        density_runs = vegas_runs_by_density[density]
        try_counts = [run["tries"] for run in density_runs]
        flip_counts = [run["flips"] for run in density_runs]
        # group flips by formula
        flips_by_formula = defaultdict(list)
        for run in density_runs:
            flips_by_formula[run["file"]].append(run["flips"])

        # match nodes and flips by file
        node_counts = [sat_nodes_by_formula[filename] for filename in flips_by_formula]
        formula_mean_flips = [mean(formula_flips) for formula_flips in flips_by_formula.values()]
        vegas_statistics.append(dict(
            alpha=density, formulas=len(node_counts), runs=len(density_runs),
            mean_tries=mean(try_counts), std_tries=stdev(try_counts),
            mean_flips=mean(flip_counts), std_flips=stdev(flip_counts),
        ))
        # give each formula equal weight
        paired_statistics.append(dict(
            alpha=density, formulas=len(node_counts), mean_nodes=mean(node_counts),
            median_nodes=median(node_counts), mean_flips=mean(formula_mean_flips),
            median_flips=median(formula_mean_flips),
        ))

    write_result_csv("table1.csv", vegas_statistics)
    write_result_csv("table2.csv", paired_statistics)


def save_vegas_try_histograms(vegas_runs):
    import matplotlib.pyplot as plt

    try_counts_by_density = defaultdict(list)
    for run in vegas_runs:
        try_counts_by_density[run["alpha"]].append(run["tries"])

    max_try_count = max(run["tries"] for run in vegas_runs)
    # center each bin on a whole number
    bin_edges = [tries + 0.5 for tries in range(max_try_count + 1)]
    try_ticks = [2 ** exponent for exponent in range(0, max_try_count.bit_length(), 2)]
    figure, panels = plt.subplots(1, len(LV_ALPHAS), figsize=(7.1, 2.45),
                                  sharex=True, sharey=True, layout="constrained")
    # draw one histogram per density
    for panel, density in zip(panels, LV_ALPHAS):
        try_counts = try_counts_by_density[density]
        panel.hist(try_counts, bins=bin_edges, color="#27658a", log=True)
        panel.set_xscale("log", base=2)
        panel.set_xlim(0.5, max_try_count + 0.5)
        panel.set_xticks(try_ticks, [str(tick) for tick in try_ticks])
        panel.set_title(rf"$\alpha={density}$ ({len(try_counts)} runs)", fontsize=10)
        panel.grid(axis="y", alpha=0.23)
        panel.set_axisbelow(True)

    panels[0].set_ylabel("Runs per bin (log scale)")
    figure.supxlabel("Tries (log scale)", fontsize=10)
    figure.savefig(OUTPUT_DIR / "experiment2_tries.pdf")
    plt.close(figure)


def estimate_probabilities():
    grouped = defaultdict(list)

    # collect all runs for each formula
    with open(OUTPUT_DIR / "lv_runs.csv", newline="") as file:
        for row in csv.DictReader(file):
            grouped[row["file"]].append(row)

    estimates = []

    for filename, runs in sorted(grouped.items()):
        # estimate the chance of success per try
        mean_tries = mean(int(row["tries"]) for row in runs)
        p_hat = 1 / mean_tries

        estimates.append({
            "file": filename,
            "n": int(runs[0]["n"]),
            "alpha": runs[0]["alpha"],
            "mean_tries": mean_tries,
            "p_hat": p_hat,
        })

    output_path = OUTPUT_DIR / "lv_probabilities.csv"

    with open(output_path, "w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["file", "n", "alpha", "mean_tries", "p_hat"],
        )
        writer.writeheader()
        writer.writerows(estimates)

    print(f"Formulas: {len(estimates)}")
    print(f"Saved: {output_path.name}")


def run_experiment3_sat():
    formulas = select_instances(20, "4.26", "SAT")
    rows = []

    # test different limits on tries
    for t in MC_T_VALUES:
        errors = 0

        for path in formulas:
            n, clauses = load_cnf_formula(path)

            # reuse the same seeds for each limit
            for seed in MC_SEEDS:
                status, _, tries, flips = monte_carlo(
                    clauses, n, t, seed
                )

                # this formula has a solution
                if status == "UNSAT":
                    errors += 1

                rows.append({
                    "file": path.name,
                    "n": n,
                    "alpha": "4.26",
                    "t": t,
                    "seed": seed,
                    "status": status,
                    "tries": tries,
                    "flips": flips,
                })

        completed = len(formulas) * len(MC_SEEDS)
        print(
            f"t={t}: {completed} runs completed, false UNSAT={errors}",
            flush=True,
        )

    output_path = OUTPUT_DIR / "mc_sat_runs.csv"

    with open(output_path, "w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "file", "n", "alpha", "t",
                "seed", "status", "tries", "flips"
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"Total runs: {len(rows)}")
    print(f"Saved: {output_path.name}")
    return rows


def compare_error_rates():
    filenames = [
        path.name
        for path in select_instances(20, "4.26", "SAT")
    ]

    # reuse the success estimates
    with open(OUTPUT_DIR / "lv_probabilities.csv", newline="") as file:
        probabilities = {
            row["file"]: float(row["p_hat"])
            for row in csv.DictReader(file)
        }

    grouped = defaultdict(list)

    # group runs by the try limit
    with open(OUTPUT_DIR / "mc_sat_runs.csv", newline="") as file:
        for row in csv.DictReader(file):
            grouped[int(row["t"])].append(row)

    summary = []

    for t in MC_T_VALUES:
        runs = grouped[t]
        # count missed solutions
        false_unsat = sum(row["status"] == "UNSAT" for row in runs)
        measured = false_unsat / len(runs)

        # chance that every try fails
        predicted = mean(
            (1 - probabilities[filename]) ** t
            for filename in filenames
        )

        summary.append({
            "t": t,
            "runs": len(runs),
            "false_unsat": false_unsat,
            "measured_error": measured,
            "predicted_error": predicted,
        })

        print(
            f"t={t}: measured={measured:.6g}, "
            f"predicted={predicted:.6g}"
        )

    output_path = OUTPUT_DIR / "mc_error_summary.csv"

    with open(output_path, "w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "t", "runs", "false_unsat",
                "measured_error", "predicted_error"
            ],
        )
        writer.writeheader()
        writer.writerows(summary)

    print(f"Saved: {output_path.name}")


def run_experiment3_unsat():
    # test formulas with no solution
    formulas = select_instances(20, "4.26", "UNSAT")
    # keep the same limit for every run
    t = 100
    rows = []

    for index, path in enumerate(formulas, start=1):
        n, clauses = load_cnf_formula(path)

        for seed in MC_SEEDS:
            status, _, tries, flips = monte_carlo(
                clauses, n, t, seed
            )

            rows.append({
                "file": path.name,
                "n": n,
                "alpha": "4.26",
                "t": t,
                "seed": seed,
                "status": status,
                "tries": tries,
                "flips": flips,
            })

        print(
            f"UNSAT formula {index}/{len(formulas)} completed",
            flush=True,
        )

    output_path = OUTPUT_DIR / "mc_unsat_runs.csv"

    with open(output_path, "w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "file", "n", "alpha", "t",
                "seed", "status", "tries", "flips"
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    unsat_count = sum(row["status"] == "UNSAT" for row in rows)
    # compare tries and flips across runs
    tries_values = [row["tries"] for row in rows]
    flips_values = [row["flips"] for row in rows]

    print(f"Formulas: {len(formulas)}")
    print(f"Runs: {len(rows)}")
    print(f"Answered UNSAT (%): {100 * unsat_count / len(rows):.6g}")
    print(f"Tries per run (min/max): {min(tries_values)}/{max(tries_values)}")
    print(f"Flips per run (min/max): {min(flips_values)}/{max(flips_values)}")
    print(f"Saved: {output_path.name}")
    return rows


def write_solver_comparison_table(backtracking_runs, vegas_runs, monte_sat_runs, monte_unsat_runs):
    # use the same size and density
    comparison_backtracking = [
        run for run in backtracking_runs if run["n"] == 20 and run["alpha"] == "4.26"
    ]
    # use backtracking to label each formula
    status_by_formula = {run["file"]: run["status"] for run in comparison_backtracking}
    comparison_vegas = [run for run in vegas_runs if run["alpha"] == "4.26"]
    # use the same limit for both groups
    comparison_monte_carlo = [run for run in monte_sat_runs if run["t"] == 100] + monte_unsat_runs

    work_summary = []
    for solver_name, correctness, work_unit, comparison_runs in (
        ("deterministic", "yes", "nodes", comparison_backtracking),
        ("Las Vegas", "yes", "flips", comparison_vegas),
        ("Monte Carlo", "no", "flips", comparison_monte_carlo),
    ):
        work_counts = [run[work_unit] for run in comparison_runs]
        # split work by the known answer
        sat_work = [run[work_unit] for run in comparison_runs if status_by_formula[run["file"]] == "SAT"]
        unsat_work = [
            run[work_unit] for run in comparison_runs if status_by_formula[run["file"]] == "UNSAT"
        ]
        work_summary.append(dict(
            solver=solver_name, always_correct=correctness,
            runs=len(comparison_runs), unit=work_unit,
            average_work=mean(work_counts), worst_work=max(work_counts),
            average_sat=mean(sat_work), average_unsat=mean(unsat_work) if unsat_work else "",
        ))

    write_result_csv("table4.csv", work_summary)


def plot_error_rates():
    import matplotlib.pyplot as plt

    with open(OUTPUT_DIR / "mc_error_summary.csv", newline="") as file:
        # sort by the try limit
        rows = sorted(
            csv.DictReader(file),
            key=lambda row: int(row["t"]),
        )

    t_values = [int(row["t"]) for row in rows]
    measured = [float(row["measured_error"]) for row in rows]
    predicted = [float(row["predicted_error"]) for row in rows]

    positive_errors = [
        error for error in measured + predicted if error > 0
    ]
    # a log scale cannot show zero
    zero_level = min(positive_errors) / 3

    # leave gaps for zero errors
    measured_positive = [
        error if error > 0 else float("nan")
        for error in measured
    ]

    fig, ax = plt.subplots(figsize=(6.5, 4))

    ax.plot(
        t_values, measured_positive,
        marker="o", color="#B14F72", label="Measured error",
    )
    ax.plot(
        t_values, predicted,
        marker="s", linestyle="--",
        color="#397D70", label="Predicted error",
    )

    zero_t = [
        t for t, error in zip(t_values, measured)
        if error == 0
    ]

    # show zeros below the smallest error
    if zero_t:
        ax.scatter(
            zero_t, [zero_level] * len(zero_t),
            marker="v", s=65, color="#B14F72",
            label="Measured = 0 (shown at bottom)",
            zorder=4,
        )

    ax.set_yscale("log")
    ax.set_ylim(zero_level / 1.5, 1)
    ax.set_xlim(0, 105)
    ax.set_xlabel("Maximum number of tries (t)")
    ax.set_ylabel("Error probability (log scale)")
    ax.set_title("Monte Carlo error (n = 20, alpha = 4.26)")
    ax.grid(True, which="both", alpha=0.25)
    ax.legend()

    fig.tight_layout()

    output_path = OUTPUT_DIR / "experiment3_error.pdf"
    fig.savefig(output_path)
    plt.close(fig)

    print(f"Saved: {output_path.name}")


def main():
    global DATA_DIR, OUTPUT_DIR
    experiment_parser = argparse.ArgumentParser(description="Run the three CMPE 300 SAT experiments.")
    experiment_parser.add_argument("--data-dir", type=Path, default=BASE_DIR,
                                   help="directory containing instances/ and answers.csv")
    experiment_parser.add_argument("--output-dir", type=Path, default=BASE_DIR,
                                   help="directory for the results and plots")
    options = experiment_parser.parse_args()
    # set the input and output folders
    DATA_DIR, OUTPUT_DIR = options.data_dir, options.output_dir
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    import matplotlib

    matplotlib.use("Agg")
    # check how density affects backtracking
    backtracking_runs = collect_phase_transition_runs()
    save_phase_transition_plots(backtracking_runs)
    # measure tries and flips
    vegas_runs = run_experiment2()
    estimate_probabilities()
    write_vegas_work_tables(backtracking_runs, vegas_runs)
    save_vegas_try_histograms(vegas_runs)
    # compare measured and predicted errors
    monte_sat_runs = run_experiment3_sat()
    compare_error_rates()
    monte_unsat_runs = run_experiment3_unsat()
    plot_error_rates()
    write_solver_comparison_table(backtracking_runs, vegas_runs, monte_sat_runs, monte_unsat_runs)


if __name__ == "__main__":
    main()
