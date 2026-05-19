class TaskPlanner:

    def __init__(self, parsed_data=None):

        self.tasks = [{"shape": "all", "color": "all"}]

        self.bin_map = {
            "red": "red",
            "green": "green",
            "blue": "blue"
        }

        self.total_objects = 10

        if parsed_data:
            self._apply(parsed_data)

    def _apply(self, data):

        if "tasks" in data and data["tasks"]:
            self.tasks = data["tasks"]

        if not self.tasks:
            self.tasks = [{"shape": "all", "color": "all"}]

        if "bin_map" in data and isinstance(data["bin_map"], dict):
            # merge with defaults
            self.bin_map.update(data["bin_map"])

        if "total_objects" in data and data["total_objects"] is not None:
            self.total_objects = data["total_objects"]

    def should_pick(self, obj):
        """
        obj = {"shape": "...", "color": "..."}
        """

        for task in self.tasks:
            shape_match = (
                task["shape"] == "all" or obj["shape"] == task["shape"]
            )

            color_match = (
                task["color"] == "all" or obj["color"] == task["color"]
            )

            if shape_match and color_match:
                return True

        return False

    def get_target_bin(self, obj):
        return self.bin_map.get(obj["color"], obj["color"])

    def __str__(self):

        task_str = []
        for t in self.tasks:
            shape = t["shape"] if t["shape"] != "all" else "objects"
            task_str.append(f"{t['color']} {shape}")

        mapping_str = []
        for k, v in self.bin_map.items():
            mapping_str.append(f"{k} → {v}")

        return f"""
Planner Config:
  Tasks: {", ".join(task_str)}
  Total Objects: {self.total_objects}
  Bin Mapping: {", ".join(mapping_str)}
"""