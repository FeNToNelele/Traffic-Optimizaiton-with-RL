import flet as ft
import run_inference, training_4_gui

simulation_speeds = {
    "Fast (~75x)" : 0.025,
    "Medium (~50x)" : 0.05,
    "Slow (~25x)" : 0.1, 
    "Very slow (~2x)" : 1
}

map_paths = {
    "Test map" : "maps/test/config.sumocfg",
    "Eger" : "maps/eger_netedit_peds/map_ped.sumocfg"
}

additional_files_test = {
    "Default (before reinforcement learning)" : None,
    "Minimized waiting time" : "maps/test/traffic_light_programming.add.xml"
}

additional_files_eger = {
    "Default (before reinforcement learning)" : None,
    "Minimized waiting time" : "maps/eger_netedit_peds/traffic_light_programming_eger_netedit_peds_default.add.xml",
    "Minimized pressure" : "maps/eger_netedit_peds/traffic_light_programming_eger_netedit_peds_pressure.add.xml",
    "Minimized queue" : "maps/eger_netedit_peds/traffic_light_programming_eger_netedit_peds_queue.add.xml",
    "Maximized average speed" : "maps/eger_netedit_peds/traffic_light_programming_eger_netedit_peds_avgspeed.add.xml",
    "Custom reward function" : "maps/eger_netedit_peds/traffic_light_programming_eger_netedit_peds_rewardfn.add.xml"
}

def main(page: ft.Page):
    page.title = "Traffic Optimization via Reinforcement Learning"
    page.vertical_alignment = ft.MainAxisAlignment.CENTER
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.window_width = 600
    page.window_height = 800
    #page.theme_mode = ft.ThemeMode.DARK

    def is_any_option_selected(element):
        return True if element.value is not None else False
    
    def open_inference_window(e):
        page.clean()
        page.add(map_selector_window)

    def open_rl_window(e):
        page.clean()
        page.add(rl_window)

    def open_main_menu(e):
        page.clean()
        page.add(main_window)

    warning_text = ft.Text(value="", size=18, color=ft.Colors.WHITE, bgcolor=ft.Colors.RED_600)

    def open_traffic_light_config_window(e):
        if not is_any_option_selected(map_dropdown):
            warning_text.value = "Please select a map."
            page.update()
        else:
            warning_text.value = ""
            page.clean()
            if map_dropdown.value == "Test map":
                page.add(test_map_traffic_light_config_window)
            elif map_dropdown.value == "Eger":
                page.add(eger_traffic_light_config_window)
    
    def open_simulation_speed_window(e):
        if is_any_option_selected(test_map_traffic_light_config_dropdown) or is_any_option_selected(eger_traffic_light_config_dropdown):
            warning_text.value = ""
            page.clean()
            page.add(simulation_speed_window)
        else:
            warning_text.value = "Please select traffic light programming."
            page.update()
    
    def open_ppo_config_window(e):
        #todo: validation
        page.clean()
        page.add(ppo_config_window)

    def start_rl(e):
        #todo: validation



        page.clean()
        page.add(in_progress_window)

    def save_net_file_path(file_picker: ft.FilePickerResultEvent):
        textfield_net_file.value = file_picker.files[0].path
        page.update()
    
    def save_route_file_path(file_picker: ft.FilePickerResultEvent):
        textfield_route_file.value = file_picker.files[0].path
        page.update()

    def is_correct_file_selected(path, searched_extension):
        file_fragments = path.split('.')
        return file_fragments[len(file_fragments) - 1] == searched_extension

    def start_inference(e):
        if not is_any_option_selected(simulation_speed_dropdown):
            warning_text.value = "Please select simulation speed."
        else:
            page.clean()
            page.add(in_progress_window)

            chosen_map = map_dropdown.value
            if chosen_map == "Test map":
                run_inference.run_inference(map_paths[map_dropdown.value],
                                            additional_files_test[test_map_traffic_light_config_dropdown.value],
                                            simulation_speeds[simulation_speed_dropdown.value])
            else:
                run_inference.run_inference(map_paths[map_dropdown.value],
                            additional_files_eger[eger_traffic_light_config_dropdown.value],
                            simulation_speeds[simulation_speed_dropdown.value])
            
            page.clean()
            page.window.close()


    main_window = ft.Column(
        [
            ft.Text("Welcome!", size=64),
            ft.Text("What would you like to do?", size=42),
            ft.ElevatedButton(
                content=ft.Container(
                    content=ft.Column(
                        [
                            ft.Text(value="Run Inference", size=28)
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=5,
                    ),
                    padding=ft.padding.all(10),
                ), on_click=open_inference_window),
            ft.ElevatedButton(
                content=ft.Container(
                    content=ft.Column(
                        [
                            ft.Text(value="Run Reinforcement Learning", size=28)
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=5,
                    ),
                    padding=ft.padding.all(10),
                ), on_click=open_rl_window),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    map_dropdown = ft.Dropdown(
        options=[
            ft.dropdown.Option("Test map"),
            ft.dropdown.Option("Eger"),
        ],
        label="Select a map...",
        padding=ft.padding.all(10)
    )

    map_selector_window = ft.Column(
        [
            ft.Text("1. Select a map", size=30),
            warning_text,
            map_dropdown,
            ft.ElevatedButton("Next", on_click=open_traffic_light_config_window),
            ft.ElevatedButton("Back", on_click=open_main_menu),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    eger_traffic_light_config_dropdown = ft.Dropdown(
        options=[
            ft.dropdown.Option("Default (before reinforcement learning)"),
            ft.dropdown.Option("Minimized waiting time"),
            ft.dropdown.Option("Minimized pressure"),
            ft.dropdown.Option("Minimized queue"),
            ft.dropdown.Option("Maximized average speed"),
            ft.dropdown.Option("Custom reward function"),
        ],
        label="Select traffic light configuration...",
        padding=ft.padding.all(10),
    )

    eger_traffic_light_config_window = ft.Column([
        ft.Text("2. Pick a traffic light configuration", size=30),
        warning_text,
        eger_traffic_light_config_dropdown,
        ft.Button("Next", on_click=open_simulation_speed_window),
        ft.Button("Back", on_click=open_inference_window),
        
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    test_map_traffic_light_config_dropdown = ft.Dropdown(
        options=[
            ft.dropdown.Option("Default (before reinforcement learning)"),
            ft.dropdown.Option("Minimized waiting time"),
            ],
        label="Select traffic light configuration...",
        padding=ft.padding.all(10),
    )

    test_map_traffic_light_config_window = ft.Column([
        ft.Text("2. Traffic light configuration", size=30),
        warning_text,
        test_map_traffic_light_config_dropdown,
        ft.Button("Next", on_click=open_simulation_speed_window),
        ft.Button("Back", on_click=open_inference_window),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    simulation_speed_dropdown = ft.Dropdown(
        options=[
            ft.dropdown.Option("Fast (~75x)"),
            ft.dropdown.Option("Medium (~50x)"),
            ft.dropdown.Option("Slow (~25x)"),
            ft.dropdown.Option("Very slow (~2x)"),
        ],
        label="Set simulation speed...",
        padding=ft.padding.all(10),
    )

    simulation_speed_window = ft.Column([
        ft.Text("3. Set simulation speed", size=30),
        warning_text,
        simulation_speed_dropdown,
        ft.ElevatedButton("Start", on_click=start_inference),
        ft.Button("Back", on_click=open_traffic_light_config_window)
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    # Reinforcement Learning Window
    net_file_picker = ft.FilePicker(on_result=save_net_file_path)
    textfield_net_file = ft.TextField("", read_only=True)
    net_file = ft.ElevatedButton("Choose .net file...",
                                 on_click=lambda _: net_file_picker.pick_files(allow_multiple=False),)
    route_file_picker = ft.FilePicker(on_result=save_route_file_path)
    textfield_route_file = ft.TextField("", read_only=True)
    route_file = ft.ElevatedButton("Choose route file...",
                                   on_click=lambda _: route_file_picker.pick_files(allow_multiple=False))
    episode_length = ft.TextField(label="Episode length", hint_text="An integer of one episode's length in SUMO ticks.")

    optimization_metrics = ft.Dropdown(
        options=[
            ft.dropdown.Option("Waiting time"),
            ft.dropdown.Option("Queue"),
            ft.dropdown.Option("Pressure"),
            ft.dropdown.Option("Average speed"),
            ft.dropdown.Option("Custom reward function"),
        ],
        label="Metric to be optimized",
        padding=ft.padding.all(10),
    )

    rl_window = ft.Column(
        [
            ft.Text("Reinforcement Learning - General Options", size=30),
            net_file_picker,
            ft.Row([textfield_net_file, net_file]),
            route_file_picker,
            ft.Row([textfield_route_file, route_file]),
            episode_length,
            optimization_metrics,
            ft.ElevatedButton("Next", on_click=open_ppo_config_window),
            ft.ElevatedButton("Back", on_click=open_main_menu),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    in_progress_window  = ft.Column([
        ft.ProgressBar(width=600, color="amber", bgcolor="#eeeeee"),
        ft.Text("Action in progress...", size=48),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    env_name = ft.TextField("", hint_text="Name of the environment where output should be saved. Traffic light programming is going to be saved under this name.")
    train_batch_size = ft.TextField("128")
    learning_rate = ft.TextField("1e-3")
    gamma_ = ft.TextField("0.95")
    lambda_ = ft.TextField("0.9")
    clip_param = ft.TextField("0.4")
    entropy_coeff = ft.TextField("0.1")
    vf_loss_coeff = ft.TextField("0.25")
    sgd_minibatch_size = ft.TextField("64")
    num_sgd_iter = ft.TextField("10")
    num_envs = ft.TextField("4")


    ppo_config_window = ft.Column([
        ft.Text("Reinforcement Learning - PPO config", size=30),
        ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Parameter")),
                ft.DataColumn(ft.Text("Value"), numeric=True),
            ],
            rows=[
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text("Environment name")),
                        ft.DataCell(env_name),
                    ],
                ),
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text("Training batch size")),
                        ft.DataCell(train_batch_size),
                    ],
                ),
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text("Learning rate")),
                        ft.DataCell(learning_rate),
                    ],
                ),
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text("Gamma")),
                        ft.DataCell(gamma_),
                    ],
                ),
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text("Lambda")),
                        ft.DataCell(lambda_),
                    ],
                ),
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text("Clip paramter")),
                        ft.DataCell(clip_param),
                    ],
                ),
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text("Entropy coefficient")),
                        ft.DataCell(entropy_coeff),
                    ],
                ),
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text("Value function loss coefficient")),
                        ft.DataCell(vf_loss_coeff),
                    ],
                ),
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text("SGD minibatch size")),
                        ft.DataCell(sgd_minibatch_size),
                    ],
                ),
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text("Number of SGD iterations")),
                        ft.DataCell(num_sgd_iter),
                    ],
                ),
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text("Number of parallel envs")),
                        ft.DataCell(num_envs),
                    ],
                ),
            ],
        ),
        ft.ElevatedButton("Start RL", on_click=start_rl),
        ft.ElevatedButton("Back", on_click=open_ppo_config_window),
    ])

    page.add(main_window)

ft.app(target=main)