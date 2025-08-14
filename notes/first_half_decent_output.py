import numpy as np
from laser_core import LaserFrame, PropertySet, Component

class SIRModel:
    def __init__(self, num_agents, transmission_rate, recovery_rate):
        # Initialize the population LaserFrame
        self.population = LaserFrame(capacity=num_agents,initial_count=num_agents)
        self.transmission_rate = transmission_rate
        self.recovery_rate = recovery_rate

        # Add disease state property (0 = Susceptible, 1 = Infected, 2 = Recovered)
        self.population.add_scalar_property("disease_state", dtype=np.int32, default=0)

        # Initialize a small fraction as infected
        initial_infected = np.random.choice(num_agents, replace=False, size=int(num_agents * 0.01))
        self.population.properties["disease_state"][initial_infected] = 1

        # Recovery timer property
        self.population.add_scalar_property("recovery_timer", dtype=np.float32, default=np.inf)
        self.population.properties["recovery_timer"][initial_infected] = self.get_recovery_time()

    def get_recovery_time(self):
        return np.random.exponential(1/self.recovery_rate)

    def update(self):
        # Transmission
        num_interactions = np.random.poisson(self.transmission_rate)
        for _ in range(num_interactions):
            infector = np.random.choice(self.population.current_count)
            if self.population.properties["disease_state"][infector] == 1 :
                infectee = np.random.choice(self.population.current_count)
                if self.population.properties["disease_state"][infectee] == 0 :
                    self.population.properties["disease_state"][infectee] = 1
                    self.population.properties["recovery_timer"][infectee] = self.get_recovery_time()

        # Recovery
        recovered = self.population.properties["recovery_timer"] <= 0
        self.population.properties["disease_state"][recovered] = 2
        self.population.properties["recovery_timer"][recovered] = np.inf
        self.population.properties["recovery_timer"][self.population.properties["disease_state"] == 1] -= 1

    def run(self, num_steps):
        for _ in range(num_steps):
            self.update()

    def plot_results(self):
        states, counts = np.unique(self.population.properties['disease_state'], return_counts=True)
        for state, count in zip(states, counts):
            plt.bar(state, count)
        plt.xticks(ticks=[0,1,2], labels=['S', 'I', 'R'])
        plt.show()
