import traci, os, sys, time

def run_inference(sumocfg_path, tl_programming, simulation_speed):
    if "SUMO_HOME" in os.environ:
        tools = os.path.join(os.environ["SUMO_HOME"], "tools")
        sys.path.append(tools)
    else:
        sys.exit("Environment variable 'SUMO_HOME' couldn't be found...")

    if tl_programming is None:
        traci.start(["sumo-gui", "-c", sumocfg_path, "--start",
            "--window-size", "1280,720"])
    else:
        traci.start(["sumo-gui", "-c", sumocfg_path, "--start",
            "--window-size", "1280,720",
            "--additional-files", tl_programming])

    while traci.simulation.getMinExpectedNumber() > 0:
        time.sleep(float(simulation_speed))
        traci.simulationStep()

    traci.close(False)