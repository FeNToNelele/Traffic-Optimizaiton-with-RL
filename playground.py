import traci, os, sys, time

if "SUMO_HOME" in os.environ:
    tools = os.path.join(os.environ["SUMO_HOME"], "tools")
    sys.path.append(tools)
else:
    sys.exit("Environment variable 'SUMO_HOME' couldn't be found...")

traci.start(["sumo-gui", "-c", "maps/eger/osm.sumocfg", "--start",
             "--window-size", "1280,720"])

while traci.simulation.getMinExpectedNumber() > 0:
    time.sleep(0.05)
    traci.simulationStep()

traci.close()