import os, json, sys, ray, sumo_rl
import numpy as np
import pandas as pd
from ray import tune
from ray.rllib.algorithms.ppo import PPOConfig
from ray.rllib.env.wrappers.pettingzoo_env import ParallelPettingZooEnv
from ray.tune.registry import register_env
from ray.rllib.policy.policy import PolicySpec

from map_config import MAPS
from callbacks import TimingLoggerCallback
from utils import setup_directories, check_sumo_home

class TrafficTraining:
    def __init__(self, env_name, chosen_map_idx):
        self.env_name = env_name
        self.chosen_map_idx = chosen_map_idx
        self.map_info = MAPS[chosen_map_idx]
        
        self.base_output_dir = os.path.expanduser(f"~/ray_results/{self.env_name}")
        self.timing_output_dir = os.path.join(self.base_output_dir, "timings")
        self.env_output_dir = f'outputs/{self.env_name}'
        self.env = None

    def create_env(self):
        """Creates the parallel environment for RL."""
        env = sumo_rl.parallel_env(
            net_file=self.map_info["net_file"],
            route_file=self.map_info["route_file"],
            out_csv_name=f"{self.env_output_dir}/ppo",
            use_gui=False,
            num_seconds=self.map_info["episode_length"],
            add_system_info=True,
            add_per_agent_info=True,
            reward_fn="pressure",
        )
        self.env = ParallelPettingZooEnv(env)
        return self.env

    def get_config(self):
        """Configures the PPO algorithm."""
        config = (
            PPOConfig()
            .training(
                train_batch_size=128,
                lr=1e-3,
                gamma=0.95,
                lambda_=0.9,
                use_gae=True,
                clip_param=0.4,
                entropy_coeff=0.1,
                vf_loss_coeff=0.25,
                minibatch_size=64,
                num_epochs=10,
            )
            .env_runners(num_env_runners=8)
            .debugging(log_level="ERROR")
            .framework(framework="torch")
            .environment(env=self.env_name)
            .callbacks(lambda: TimingLoggerCallback(self.env_name, self.map_info["target_dir"]))
        )

        policies = {
            f"policy_for_{agent_id}": PolicySpec(
                observation_space=obs_space,
                action_space=self.env.action_space[agent_id],
            )
            for agent_id, obs_space in self.env.observation_space.items()
        }

        config.multi_agent(
            policies=policies,
            policy_mapping_fn=lambda agent_id, *args, **kwargs: f"policy_for_{agent_id}",
            policies_to_train=list(policies.keys()),
        )

        return config

    def save_config(self, config):
        """Saves the configuration to a JSON file."""
        with open(f'{self.env_output_dir}/ppoConfig.json', 'w') as file:
            json.dump(str(config.to_dict()), file, indent=4)

    def run_training(self, config):
        """Runs the training using Ray Tune."""
        tune.run(
            "PPO",
            name="PPO",
            stop={"timesteps_total": 1024},
            checkpoint_freq=10,
            storage_path=self.base_output_dir,
            config=config.to_dict(),
        )

if __name__ == "__main__":
    check_sumo_home()

    print("Please enter the name of the directory where logs will be stored: ")
    env_name = input()
    print(f"Logs will be located under outputs/{env_name}")

    print("Which map would you like to run RL on?\n"
          "[0: Test, 1: Eger without peds, 2: Eger with peds, 3: Eger realistic, 4: Eger circular]")
    
    try:
        chosen_map_idx = int(input())
        if chosen_map_idx not in MAPS:
            raise ValueError
    except ValueError:
        sys.exit("Invalid map selection.")

    trainer = TrafficTraining(env_name, chosen_map_idx)
    setup_directories(trainer.base_output_dir, trainer.timing_output_dir, trainer.env_output_dir)

    ray.init()
    env = trainer.create_env()
    register_env(env_name, lambda config: env)
    
    print(f'Registered environment: {env_name}')

    config = trainer.get_config()
    trainer.save_config(config)
    trainer.run_training(config)
