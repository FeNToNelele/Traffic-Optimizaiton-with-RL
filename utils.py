import os

def setup_directories(base_output_dir, timing_output_dir, env_output_dir):
    """Creates the necessary directories for training logs and outputs."""
    os.makedirs(base_output_dir, exist_ok=True)
    os.makedirs(timing_output_dir, exist_ok=True)
    os.makedirs(env_output_dir, exist_ok=True)
    print(f"Directories setup in {base_output_dir} and {env_output_dir}")

def check_sumo_home():
    """Checks if SUMO_HOME environment variable is set and adds tools to sys.path."""
    if "SUMO_HOME" not in os.environ:
        import sys
        sys.exit("Environment variable 'SUMO_HOME' couldn't be found...")
    
    import sys
    tools = os.path.join(os.environ["SUMO_HOME"], "tools")
    if tools not in sys.path:
        sys.path.append(tools)
    return os.environ["SUMO_HOME"]
