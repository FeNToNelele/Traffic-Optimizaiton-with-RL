import sumo_rl, time

env = sumo_rl.parallel_env(
    net_file="maps/eger_netedit_peds/map_w_peds.net.xml",
    route_file="maps/eger_netedit_peds/merged_routes.rou.xml",
    out_csv_name="outputs/test_run",
    use_gui=True,  # Use GUI to visualize the simulation
    num_seconds=3600,
    render_mode="human",
    additional_sumo_cmd="--log logfile.txt",
)
env.reset()
for _ in range(200):  # Step through the environment
    actions = {agent: env.action_space(agent).sample() for agent in env.agents}
    obs, rewards, terminated, truncated, info = env.step(actions)
    time.sleep(0.025)
    if all(terminated.values()):
        break
env.close()
