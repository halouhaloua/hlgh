from function.agent import tools


FUNCTIONS = [{
        "name": "path_planner",
        "description": "路径规划工具，用于规划两个坐标之间的路径",
        "parameters": {
            "type": "object",
            "properties": {
                "start": {
                    "type": "array",
                    "description": "起点经度、纬度坐标，如：[122,26]",
                },
                "end": {
                    "type": "array",
                    "description": "终点经度、纬度坐标，如：[122,26]",
                },
            },
            "required": ["start", "end"]
        }
    }]

AVAILABLE_FUNCTIONS = {'path_planner': tools.path_planner,}





