import polars as pl
import laser_measles as measles

# Single-community scenario: 10,000 people, no vaccination (mcv1=0.0)
scenario = pl.DataFrame({
    "id": ["community_0"],
    "lat": [0.0],
    "lon": [0.0],
    "pop": [10_000],
    "mcv1": [0.0],
})

# Print the scenario data
print(scenario)
