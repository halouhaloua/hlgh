import json
from function.path_plan.plan_multi_leg_path import plan_multi_leg_path


#----------------------------- 示例工具函数 -----------------------------
# 获取天气
def get_current_weather(location, unit='fahrenheit'):
    location = location.lower()
    if 'tokyo' in location:
        return json.dumps({'location': 'Tokyo', 'temperature': '10', 'unit': 'celsius'})
    elif 'san francisco' in location:
        return json.dumps({'location': 'San Francisco', 'temperature': '72', 'unit': 'fahrenheit'})
    elif 'paris' in location:
        return json.dumps({'location': 'Paris', 'temperature': '22', 'unit': 'celsius'})
    else:
        return json.dumps({'location': location, 'temperature': 'unknown'})

#------------------------- 路径规划工具函数 --------------------------
# 获取巡航路径
def path_planner(start: list, end: list):
    params = {
        'start':start,
        'end':end,
        'waypoints': [],
        'speed': 30.0
    }
    detail =  plan_multi_leg_path(**params)
    path = detail['full_path']


    if len(path) > 4:
        waypoint_idx_1 = int(len(path) / 4 * 2)
        waypoint_idx_2 = int(len(path) / 4 * 3)
        waypoints = [path[waypoint_idx_1], path[waypoint_idx_2]]
    else:
        waypoints = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)

    description = ('巡逻路径完毕，相关信息如下：' + '\n' +
                f'船只的起点为{start}，终点为{end}，途经{waypoints}。'
                )

    result = {'description': description,
              'response': {"type":"path",
                           "path":path}}

    return result

