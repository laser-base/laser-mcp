import sys
from typing import Tuple

from laser.measles.abm import components
from laser.measles.components import create_component


def run_abm_single_patch(population: int, days: int) -> Tuple[int, int, int]:
    infection_params = components.InfectionParams(
        beta=2.0,
        seasonality=0.0,
        distance_exponent=20.0,
        mixing_scale=0.01,
    )

    raise RuntimeError(
        "Insufficient laser.measles ABM API details in the provided documentation excerpt to assemble and run the ABM.\n"
        "Known pieces: components.InfectionParams and create_component.\n"
        "Missing in excerpt: ABM model class, scenario/patch or agent population construction, scheduling/run API, "
        "and state-tracking component for S/I/R extraction.\n"
        "Please provide the ABM assembly example or the relevant class/function names to build and run the model."
    )


if __name__ == "__main__":
    try:
        S_final, I_final, R_final = run_abm_single_patch(population=10_000, days=50)
        print(f"Final counts after 50 days -> S: {S_final}, I: {I_final}, R: {R_final}")
    except RuntimeError as e:
        sys.stderr.write(str(e) + "\n")
        sys.exit(1)
