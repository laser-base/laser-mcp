from laser.measles.compartmental import Model, CompartmentalParams, components, create_component, synthetic

def main():
    # Single unvaccinated community of 50,000, daily steps for 1 year
    scenario = synthetic.single_patch_scenario(population=50_000, mcv1_coverage=0.0)
    params = CompartmentalParams(num_ticks=365, seed=42, start_time="2000-01-01")

    init_params = components.InitializeEquilibriumStatesParams(R0=1.0)
    seeding_params = components.InfectionSeedingParams(
        target_patches=["patch_0"],
        infections_per_patch=5,
    )
    infection_params = components.InfectionParams(seasonality=0.15)

    model = Model(scenario, params, name="single_unvaccinated_community")

    model.components = [
        components.NoBirthsProcess,
        create_component(components.InitializeEquilibriumStatesProcess, params=init_params),
        create_component(components.InfectionSeedingProcess, params=seeding_params),
        create_component(components.InfectionProcess, params=infection_params),
        components.StateTracker,
    ]

    model.run()

    final_state = model.state  # shape: (num_patches, 4)
    S = int(final_state[:, 0].sum())
    E = int(final_state[:, 1].sum())
    I = int(final_state[:, 2].sum())
    R = int(final_state[:, 3].sum())

    print(f"S: {S}")
    print(f"E: {E}")
    print(f"I: {I}")
    print(f"R: {R}")

if __name__ == "__main__":
    main()
