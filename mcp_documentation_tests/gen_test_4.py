from laser_measles import synthetic, components, Model, CompartmentalParams, create_component

def main():
    population = 50_000
    num_ticks = 365  # daily timesteps for one year

    scenario = synthetic.single_patch_scenario(population=population, mcv1_coverage=0.0)
    params = CompartmentalParams(num_ticks=num_ticks, seed=42, start_time="2000-01")
    model = Model(scenario, params, name="single_unvaccinated_one_year")

    init_params = components.InitializeEquilibriumStatesParams(R0=1.0)
    infection_params = components.InfectionParams(seasonality=0.15)

    model.components = [
        create_component(components.InitializeEquilibriumStatesProcess, params=init_params),
        create_component(components.ImportationPressureProcess),
        create_component(components.InfectionProcess, params=infection_params),
        create_component(components.VitalDynamicsProcess),
        create_component(components.StateTracker),
    ]

    model.run()

    S_end = int(model.patches.states.S.sum())
    I_end = int(model.patches.states.I.sum())
    print(f"Final Susceptible: {S_end}")
    print(f"Final Infectious: {I_end}")

if __name__ == "__main__":
    main()
