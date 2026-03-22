import os
import sys
import traci
import matplotlib.pyplot as plt
from datetime import datetime

def observe_simulation(sumocfg_file, simulation_length=4000, custom_tl_programming=None):
    """
    Run a SUMO simulation and collect traffic data every 5 ticks.
    
    Args:
        sumocfg_file (str): Path to the SUMO configuration file
        simulation_length (int): Duration of simulation in seconds
    
    Returns:
        tuple: (time_steps, vehicle_data, pedestrian_data)
            vehicle_data: dict with 'counts' and 'avg_speeds'
            pedestrian_data: dict with 'counts' and 'avg_speeds'
    """
    # Sumo binary and config paths


    sumo_binary = "sumo-gui" if 'SUMO_HOME' in os.environ else "sumo"
    
    sumo_cmd = None
    if custom_tl_programming:
        sumo_cmd = [sumo_binary, "-c", sumocfg_file, "--start", "--additional-files", custom_tl_programming]
    else:
        sumo_cmd = [sumo_binary, "-c", sumocfg_file, "--start"]
    
    # Data collection containers
    time_steps = []
    vehicle_data = {'counts': [], 'avg_speeds': []}
    pedestrian_data = {'counts': [], 'avg_speeds': []}
    
    try:
        # Start the simulation
        traci.start(sumo_cmd)
        
        print(f"Simulation started at {datetime.now()}. Collecting data every 5 steps...")
        
        # Main simulation loop
        for step in range(simulation_length):
            traci.simulationStep()
            
            # Collect data every 5 steps
            if step % 5 == 0:
                # Vehicle metrics
                vehicle_ids = traci.vehicle.getIDList()
                num_vehicles = len(vehicle_ids)
                vehicle_avg_speed = calculate_average_speed(vehicle_ids, traci.vehicle.getSpeed) if num_vehicles > 0 else 0
                
                # Pedestrian metrics
                pedestrian_ids = traci.person.getIDList()
                num_pedestrians = len(pedestrian_ids)
                pedestrian_avg_speed = calculate_average_speed(pedestrian_ids, traci.person.getSpeed) if num_pedestrians > 0 else 0
                
                # Store the collected data
                time_steps.append(step)
                vehicle_data['counts'].append(num_vehicles)
                vehicle_data['avg_speeds'].append(vehicle_avg_speed)
                pedestrian_data['counts'].append(num_pedestrians)
                pedestrian_data['avg_speeds'].append(pedestrian_avg_speed)
                
                print(f"Step {step}: "
                      f"Vehicles={num_vehicles} ({vehicle_avg_speed:.2f} m/s), "
                      f"Pedestrians={num_pedestrians} ({pedestrian_avg_speed:.2f} m/s)")
        
        print(f"Simulation completed at {datetime.now()}.")
        return time_steps, vehicle_data, pedestrian_data
        
    except traci.exceptions.FatalTraCIError as e:
        print(f"Simulation error: {e}")
        return None, None, None
    finally:
        traci.close()
        sys.stdout.flush()

def calculate_average_speed(entity_ids, speed_function):
    """Helper function to calculate average speed for vehicles or pedestrians"""
    total_speed = sum(speed_function(entity_id) for entity_id in entity_ids)
    return total_speed / len(entity_ids)

def export_measurements(time_steps, vehicle_data, pedestrian_data, export_path):
    """
    Export simulation measurements to a CSV file.
    
    Args:
        time_steps: List of simulation steps when data was collected
        vehicle_data: Dictionary with 'counts' and 'avg_speeds'
        pedestrian_data: Dictionary with 'counts' and 'avg_speeds'
        export_path: Path to output CSV file
    """
    try:
        with open(export_path, mode="w") as file:
            # Write header
            file.write("time_step,vehicle_count,vehicle_avg_speed,pedestrian_count,pedestrian_avg_speed\n")
            
            # Write data rows
            for i in range(len(time_steps)):
                file.write(
                    f"{time_steps[i]},"
                    f"{vehicle_data['counts'][i]},"
                    f"{vehicle_data['avg_speeds'][i]:.2f},"
                    f"{pedestrian_data['counts'][i]},"
                    f"{pedestrian_data['avg_speeds'][i]:.2f}\n"
                )
        print(f"Data successfully exported to {export_path}")
    except Exception as e:
        print(f"Error exporting data: {e}")

if __name__ == "__main__":
    # Check if SUMO_HOME is set
    if 'SUMO_HOME' in os.environ:
        tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
        sys.path.append(tools)
    else:
        sys.exit("Please declare environment variable 'SUMO_HOME'")
    
    # Configuration
    sumocfg_file = "./maps/eger_netedit_peds/map_ped.sumocfg"
    export_path = './outputs/eger_netedit_peds_no_rl/observation.csv'
    custom_tl_programming_path = "" # leave blank to use default programming
    os.makedirs(os.path.dirname(export_path), exist_ok=True)
    
    # Run the simulation
    time_steps, vehicle_data, pedestrian_data = observe_simulation(
        sumocfg_file=sumocfg_file, 
        simulation_length=4000,
        custom_tl_programming=custom_tl_programming_path
    )
    
    # Export and visualize results if simulation was successful
    if time_steps is not None:
        export_measurements(time_steps, vehicle_data, pedestrian_data, export_path)