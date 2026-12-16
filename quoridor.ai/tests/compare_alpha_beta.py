"""Print node counts and times for Minimax and Alpha-Beta.

Run from the qouridor-ai folder:  python -m tests.compare_alpha_beta
"""

from time import perf_counter

from ai.alpha_beta import alpha_beta_search
from tests.comparison import make_state, run_minimax

CASES = [
    ("Opening, 10 walls each", make_state(), 2),
    ("Blue about to win", make_state(red=(5, 6), blue=(7, 2)), 2),
    ("Middle game, 1 wall each",
     make_state(red=(5, 4), blue=(3, 4), walls=(1, 1)), 3),
    ("No walls", make_state(red=(5, 4), blue=(3, 4), walls=(0, 0)), 4),
    ("No walls", make_state(red=(5, 4), blue=(3, 4), walls=(0, 0)), 6),
]


def main():
    print("| Position | Depth | Minimax nodes | Alpha-Beta nodes | Saved "
          "| Minimax time | Alpha-Beta time | Same result |")
    print("|---|---|---|---|---|---|---|---|")

    for name, state, depth in CASES:
        start = perf_counter()
        score, action, full = run_minimax(state, depth)
        middle = perf_counter()
        result = alpha_beta_search(state, depth)
        end = perf_counter()

        same = (result.score, result.action) == (score, action)

        print(f"| {name} | {depth} | {full:,} | {result.nodes:,} "
              f"| {1 - result.nodes / full:.1%} | {middle - start:.2f} s "
              f"| {end - middle:.2f} s | {'yes' if same else 'NO'} |",
              flush=True)


if __name__ == "__main__":
    main()
