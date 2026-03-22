import os, json, sys, ray, sumo_rl
import numpy as np
import pandas as pd
from ray import tune
from ray.rllib.algorithms.ppo import PPOConfig
from ray.rllib.env.wrappers.pettingzoo_env import ParallelPettingZooEnv
from ray.tune.registry import register_env

from ray.tune import Callback
from ray.rllib.algorithms.callbacks import DefaultCallbacks
from ray.rllib.policy.policy import PolicySpec

from datetime import datetime

import xml.etree.ElementTree as ET
from xml.dom import minidom

if "SUMO_HOME" in os.environ:
    tools = os.path.join(os.environ["SUMO_HOME"], "tools")
    sys.path.append(tools)
else:
    sys.exit("Environment variable 'SUMO_HOME' couldn't be found...")

class TimingLoggerCallback(DefaultCallbacks):
    global map_infos, chosen_map_idx, env_name

    def __init__(self):
        self.timing = dict()
        self.best_mean_reward = float('-inf')
        self.step_count = 0

    def on_episode_end(self, *, worker, base_env, policies, episode, **kwargs):
        if self.best_mean_reward < episode.total_reward:
            print(f"Reward improvement: {self.best_mean_reward} -> {episode.total_reward}")
            self.best_mean_reward = episode.total_reward

            sumo_environment = base_env.envs[0].par_env.unwrapped.env
            traffic_signals = sumo_environment.traffic_signals

            self.clean_timing_log(traffic_signals)
            self.rewrite_traffic_light_programming()
            self.reset_timing_log()
        else:
            print("No improvement in this episode.")
    
        with open(f'outputs/{env_name}/reward_progress_during_training.txt', 'a') as file:
            file.write(f"{str(episode.total_reward)}\n")

    def clean_timing_log(self, traffic_signals):
        for traffic_signal_id, traffic_signal in traffic_signals.items():
            cleaned_log = []
            timing_log = traffic_signal.timing_log

            start_duration, previous_state = timing_log[0]
            total_duration = start_duration

            for i in range(1, len(timing_log)):
                duration, current_state = timing_log[i]
                if current_state == previous_state:
                    total_duration = duration
                else:
                    cleaned_log.append((total_duration, previous_state))
                    
                    # reset for the new state
                    previous_state = current_state
                    total_duration = duration

            cleaned_log.append((total_duration, previous_state)) # save final state
            self.timing.update({traffic_signal_id : cleaned_log})
        
        print("Timing log has been cleaned.")
    
    def rewrite_traffic_light_programming(self):
        if not self.timing: # this occours only once, when Ray inits for the first time during RL
            return

        root = ET.Element("additional")

        for traffic_light_id, phases in self.timing.items():
            traffic_light_logic = ET.SubElement(root, "tlLogic", {
                "id": traffic_light_id,
                "offset": "0",
                "type": "static"
            })

            for duration, state in phases:
                ET.SubElement(traffic_light_logic, "phase", {
                    "duration": str(duration),
                    "state": state
                })

        xml_str = ET.tostring(root, encoding="utf-8")

        xml_human_readable = minidom.parseString(xml_str).toprettyxml(indent="  ")

        with open(f"{maps[chosen_map_idx]["target_dir"]}/traffic_light_programming_{env_name}.add.xml", "w") as f:
            f.write(xml_human_readable)
        
        print("New traffic light programming has been saved.")

    def reset_timing_log(self):
        self.timing = {}

def create_env(*args):
    global env_name, chosen_map_idx, maps
    
    """
    Creates the parallel environment for RL.
    """

    """
    All reward functions: (see traffic_signal.py in SUMO-RL)
        Default: "diff-waiting-time" _diff_waiting_time_reward,
        "diff-waiting-time-peds": _diff_waiting_time_with_peds
        "average-speed": _average_speed_reward,
        "queue": _queue_reward,
        "pressure": _pressure_reward,
    """

    env = sumo_rl.parallel_env(
        net_file = maps[chosen_map_idx]["net_file"],
        route_file = maps[chosen_map_idx]["route_file"],
        out_csv_name=f"outputs/{env_name}/ppo",
        use_gui=False,

        num_seconds=maps[chosen_map_idx]["episode_length"],
        #render_mode="human",
        add_system_info=True,
        add_per_agent_info=True,
        reward_fn = "pressure",
    )

    return ParallelPettingZooEnv(env)

def policy_mapping_fn(agent_id, episode=None, worker=None):
    return f"policy_for_{agent_id}"

env_name = ""

if __name__ == "__main__":
    print("Please enter the name of the directory where logs will be stored: ")
    env_name = input()
    print(f"Logs will be located under outputs/{env_name}")

    base_output_dir = os.path.expanduser(f"~/ray_results/{env_name}")
    timing_output_dir = os.path.join(base_output_dir, "timings")

    maps = {
        0 : {
            "target_dir" : "maps/test",
            "net_file" : "maps/test/test.net.xml",
            "route_file" : "maps/test/test_flow.rou.xml",
            "episode_length" : 1300
        },
        1 : {
            "target_dir" : "maps/eger_netedit_wo_peds",
            "net_file" : "maps/eger_netedit_wo_peds/map.net.xml",
            "route_file" : "maps/eger_netedit_wo_peds/flow_veh.rou.xml",
            "episode_length" : 4000
        },
        2 : {
            "target_dir" : "maps/eger_netedit_peds",
            "net_file" : "maps/eger_netedit_peds/map_w_peds.net.xml",
            "route_file" : "maps/eger_netedit_peds/merged_routes.rou.xml",
            "episode_length" : 4000
        },
        3 : {
            "target_dir" : "maps/eger_netedit_realistic",
            "net_file" : "maps/eger_netedit_realistic/map.net.xml",
            "route_file" : "maps/eger_netedit_realistic/merged_routes.rou.xml",
            "episode_length" : 4000
        },
        4 : {
            "target_dir" : "maps/eger_netedit_circular",
            "net_file" : "maps/eger_netedit_circular/map.net.xml",
            "route_file" : "maps/eger_netedit_circular/merged_routes.rou.xml",
            "episode_length" : 4000
        }
    }

    print("Which map would you like to run RL on?\n[0: Test, 1: Eger without pedestrians, 2: Eger with pedestrians, 3: Eger with realistic timings]")
    chosen_map_idx = int(input())

    os.makedirs(base_output_dir, exist_ok=True)
    os.makedirs(timing_output_dir, exist_ok=True)

    ray.init()
    env = create_env()
    register_env(env_name, lambda config: env)
    
    print('Registered env.')

    config = PPOConfig()
    config = config.training(
        train_batch_size=128,
        lr=1e-3,
        gamma=0.95,
        lambda_=0.9,
        use_gae=True,
        clip_param=0.4,
        grad_clip=None,
        entropy_coeff=0.1,
        vf_loss_coeff=0.25,
        sgd_minibatch_size=64,
        num_sgd_iter=10,
    )

    """config = config.training(
        train_batch_size=16,  # Match 1 episode
        lr=0,  # Disable learning
        gamma=0.95,
        lambda_=0.9,
        use_gae=True,
        clip_param=0.4,
        grad_clip=None,
        entropy_coeff=0,  # Disable entropy bonus
        vf_loss_coeff=0,  # Disable value function updates
        sgd_minibatch_size=8,  # Irrelevant (no training)
        num_sgd_iter=1,  # Skip SGD steps
    )"""

    config = config.rollouts(num_rollout_workers=8)
    config = config.debugging(log_level="ERROR")
    config = config.framework(framework="torch")
    config = config.environment(env=env_name)
    config = config.callbacks(TimingLoggerCallback)

    policies = {
        f"policy_for_{agent_id}": PolicySpec(
            observation_space=obs_space,
            action_space=act_space,
        )
        for agent_id, obs_space in env.observation_space.items()
        for act_space in [env.action_space[agent_id]]
    }

    config = config.multi_agent(
        policies=policies,
        policy_mapping_fn=policy_mapping_fn,
        policies_to_train=list(policies.keys()),
    )

    os.makedirs(f'outputs/{env_name}', exist_ok=True)
    with open(f'outputs/{env_name}/ppoConfig.json', 'w') as file:
        json.dump(str(config.to_dict()), file, indent=4)

    tune.run(
        "PPO",
        name="PPO",
        stop={"timesteps_total": 160000},
        checkpoint_freq=10,
        storage_path=base_output_dir,
        config=config.to_dict(),
    )
