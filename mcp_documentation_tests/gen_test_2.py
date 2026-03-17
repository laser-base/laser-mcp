from laser.measles.abm import ABMModel, ABMParams
from laser.measles import synthetic  # Assumes synthetic.single_patch_scenario is available as shown in docs

def main():
    # Create a single unvaccinated community of 10,000 people
    scenario = synthetic.single_patch_scenario(population=10_000, mcv1_coverage=0.0)

    # Configure ABM for 20 daily timesteps
    params = ABMParams(
        num_ticks=20,   # 20 days
        seed=12345
    )

    # Initialize and run the ABM
    model = ABMModel(scenario, params)
    model.run()

    # Attempt to display the final state of the population.
    printed = False

    if hasattr(model, "states"):
        states_obj = getattr(model, "states")
        try:
            keys = list(states_obj.keys()) if hasattr(states_obj, "keys") else []
            if all(k in keys for k in ("S", "E", "I", "R")):
                print("Final state distribution (end of day 20):")
                print(f"S: {states_obj['S']}")
                print(f"E: {states_obj['E']}")
                print(f"I: {states_obj['I']}")
                print(f"R: {states_obj['R']}")
                printed = True
        except Exception:
            pass

    if not printed and hasattr(model, "get_state_counts") and callable(getattr(model, "get_state_counts")):
        try:
            counts = model.get_state_counts()
            print("Final state distribution (end of day 20):")
            for k in ("S", "E", "I", "R"):
                if k in counts:
                    print(f"{k}: {counts[k]}")
            printed = True
        except Exception:
            pass

    if not printed and hasattr(model, "agents"):
        try:
            from collections import Counter
            agent_list = list(model.agents)
            states = [getattr(a, "state", None) for a in agent_list]
            c = Counter(states)
            print("Final state distribution (end of day 20):")
            for k in ("S", "E", "I", "R"):
                if k in c:
                    print(f"{k}: {c[k]}")
            printed = True
        except Exception:
            pass

    if not printed:
        print("Simulation completed. Final state distribution not available via documented ABM API in the provided context.")

if __name__ == "__main__":
    main()
