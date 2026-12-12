import os
import xml.etree.ElementTree as ET
from xml.dom import minidom
from ray.rllib.algorithms.callbacks import DefaultCallbacks

class TimingLoggerCallback(DefaultCallbacks):
    def __init__(self, env_name, target_dir):
        super().__init__()
        self.timing = dict()
        self.best_mean_reward = float('-inf')
        self.step_count = 0
        self.env_name = env_name
        self.target_dir = target_dir

    def on_episode_end(self, *, episode, env_runner=None, env=None, base_env=None, **kwargs):
        # Handle different Ray versions/stacks to find the underlying SUMO environment
        sumo_environment = None
        
        # Try finding it in the provided env
        for candidate in [env, base_env]:
            if candidate is None:
                continue
            
            # Try various unwrapping paths
            try:
                # 1. Direct unwrapped (gym/pettingzoo standard)
                unwrapped = candidate.unwrapped
                # 2. sumo-rl specific (SumoEnvironmentPZ -> SumoEnvironment)
                sumo_environment = getattr(unwrapped, 'env', unwrapped)
                if hasattr(sumo_environment, 'traffic_signals'):
                    break
            except Exception:
                pass
            
            if base_env and hasattr(base_env, 'envs'):
                try:
                    # 3. Old RLlib BaseEnv path
                    unwrapped = base_env.envs[0].par_env.unwrapped
                    sumo_environment = getattr(unwrapped, 'env', unwrapped)
                    if hasattr(sumo_environment, 'traffic_signals'):
                        break
                except Exception:
                    pass

        # In Ray 3.0+, use get_return() instead of total_reward
        total_reward = getattr(episode, 'total_reward', None)
        if total_reward is None and hasattr(episode, 'get_return'):
            total_reward = episode.get_return()

        if total_reward is not None and self.best_mean_reward < total_reward:
            print(f"Reward improvement: {self.best_mean_reward} -> {total_reward}")
            self.best_mean_reward = total_reward

            if sumo_environment and hasattr(sumo_environment, 'traffic_signals'):
                traffic_signals = sumo_environment.traffic_signals
                self.clean_timing_log(traffic_signals)
                self.rewrite_traffic_light_programming()
                self.reset_timing_log()
            else:
                print("Warning: Could not find traffic_signals in environment.")
        else:
            print("No improvement in this episode.")
    
        output_path = f'outputs/{self.env_name}/reward_progress_during_training.txt'
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, 'a') as file:
            file.write(f"{str(total_reward)}\n")

    def clean_timing_log(self, traffic_signals):
        for traffic_signal_id, traffic_signal in traffic_signals.items():
            cleaned_log = []
            timing_log = traffic_signal.timing_log

            if not timing_log:
                continue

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
        if not self.timing: # this occurs only once, when Ray inits for the first time during RL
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

        save_path = f"{self.target_dir}/traffic_light_programming_{self.env_name}.add.xml"
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        with open(save_path, "w") as f:
            f.write(xml_human_readable)
        
        print(f"New traffic light programming has been saved to {save_path}.")

    def reset_timing_log(self):
        self.timing = {}
