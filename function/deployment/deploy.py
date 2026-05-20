import numpy as np
from function.settings import BASE_LINE
from function.patrol import patrol_planner
from shapely.geometry import Polygon, Point
from scipy.optimize import linear_sum_assignment
from function.forecast.path_predict import ShipPathPredictor
from function.tools import calculate_distance, calculate_bearing, points_on_radius_circle
from function.deployment.interpolate_coordinate import interpolate_coords


def assign_ships_to_targets(ship_dict, target_list):
    """
    【循环分配版】船多目标少时，剩余船只重复分配目标
    所有船只都会被分配，无限循环使用目标坐标
    函数接口、返回值与原代码完全兼容
    """
    final_result = {}
    remaining_ships = ship_dict.copy()

    while remaining_ships:
        ship_ids = list(remaining_ships.keys())
        ship_coords = list(remaining_ships.values())
        num_ships = len(ship_ids)
        num_targets = len(target_list)

        distance_matrix = np.zeros((num_ships, num_targets))
        for i in range(num_ships):
            for j in range(num_targets):
                distance_matrix[i][j] = calculate_distance(ship_coords[i], target_list[j])

        row_ind, col_ind = linear_sum_assignment(distance_matrix)

        for r, c in zip(row_ind, col_ind):
            ship_id = ship_ids[r]
            # ✅ 修复：存储为元组，而不是列表
            final_result[ship_id] = tuple(target_list[c])

        for r in row_ind:
            del remaining_ships[ship_ids[r]]

    return final_result

def deploy_coordinate(ships: dict,
                      path: list | None,
                      heading: float | None,
                      coordinate: list,
                      type_: str,
                      r:int | float,
                      base_line = BASE_LINE['diaoyu_points'],
                      default_gap:float = 6,
                      ):
    ship_num = len(ships)
    deploy_ring = interpolate_coords(base_line, interval=0.05)
    refer_coordinate = coordinate

    if heading is not None:
        predict_path = ShipPathPredictor(heading=heading,
                                         speed=20.0,
                                         position=coordinate,
                                         destination_zone=base_line).predict_path()['full_path']
        y = None
        for point in predict_path:
            z = y
            if Polygon(deploy_ring).contains(Point(point)):
                x = 1
            else:
                x = 0
            y = x
            if z is not None and  z - y != 0:
                refer_coordinate = point
                print('heading model calculate')
                break

    if path is not None:
        y = None
        for point in path:
            z = y
            if Polygon(deploy_ring).contains(Point(point)):
                x = 1
            else:
                x = 0
            y = x
            if z is not None and  z - y != 0:
                refer_coordinate = point
                print('path model calculate')
                break

    angle = None
    base_deploy_coordinate = None
    if type_ == 'hidden':
        lon = sum([i[0] for i in base_line]) / len(base_line)
        lat = sum([i[1] for i in base_line]) / len(base_line)
        p = [lon, lat]
        circle = points_on_radius_circle(coordinate, (r + 5) * 1.852, 360)
        deploy_ring = circle
        base_deploy_coordinate = patrol_planner.find_closest_point_on_path(p, circle)
        angle = 360 - calculate_bearing(base_deploy_coordinate['closest_point'], coordinate)

    if type_ == 'threaten':
        lon = sum([i[0] for i in base_line]) / len(base_line)
        lat = sum([i[1] for i in base_line]) / len(base_line)
        p = [lon, lat]
        circle = points_on_radius_circle(coordinate, (r - 5) * 1.852, 360)
        deploy_ring = circle
        base_deploy_coordinate = patrol_planner.find_closest_point_on_path(p, circle)
        angle = 360 - calculate_bearing(base_deploy_coordinate['closest_point'], coordinate)

    if type_ == 'normal':
        base_deploy_coordinate = patrol_planner.find_closest_point_on_path(refer_coordinate, deploy_ring)
        angle = 360 - calculate_bearing(base_deploy_coordinate['closest_point'], refer_coordinate)

    deploy_coordinate = []
    idx = base_deploy_coordinate['index']

    if ship_num % 2 == 1:
        right_coordinate = deploy_ring[idx:] + deploy_ring[:idx]
        left_coordinate = right_coordinate[::-1]

        left_num = ship_num // 2
        right_num = ship_num // 2

        left_gap_dis = [default_gap] * left_num
        right_gap_dis = [default_gap] * right_num

        i = 0
        base_point = base_deploy_coordinate['closest_point']
        for coor in left_coordinate:
            if i >= left_num:
                break
            dis = calculate_distance(coor, base_point, 'nmi')
            if dis >= left_gap_dis[i]:
                deploy_coordinate.append(coor)
                base_point = coor
                i += 1

        i = 0
        base_point = base_deploy_coordinate['closest_point']
        for coor in right_coordinate:
            if i >= right_num:
                break
            dis = calculate_distance(coor, base_point, 'nmi')
            if dis >= right_gap_dis[i]:
                deploy_coordinate.append(coor)
                base_point = coor
                i += 1

    else:
        right_coordinate = deploy_ring[idx:] + deploy_ring[:idx]
        left_coordinate = right_coordinate[::-1]

        left_num = ship_num // 2 - 1
        right_num = ship_num // 2

        left_gap_dis = [default_gap] * left_num
        right_gap_dis = [default_gap] * right_num

        base_point = base_deploy_coordinate['closest_point']
        i = 0
        for coor in left_coordinate:
            if i >= left_num:
                break
            dis = calculate_distance(coor, base_point, 'nmi')
            if dis >= left_gap_dis[i]:
                deploy_coordinate.append(coor)
                base_point = coor
                i += 1

        i = 0
        base_point = base_deploy_coordinate['closest_point']
        for coor in right_coordinate:
            if i >= right_num:
                break
            dis = calculate_distance(coor, base_point, 'nmi')
            if dis >= right_gap_dis[i]:
                deploy_coordinate.append(coor)
                base_point = coor
                i += 1

    deploy_coordinate.append(base_deploy_coordinate['closest_point'])
    result = assign_ships_to_targets(ships, deploy_coordinate)

    return deploy_coordinate, angle, result


def group_ships_by_target(assignment_result):
    """
    将分配结果按【目标坐标】分组，同一个目标的船只放在一起
    """
    grouped = {}
    for ship_id, target_coord in assignment_result.items():
        # ✅ 自动兼容 list / tuple
        key = tuple(target_coord)
        if key not in grouped:
            grouped[key] = []
        grouped[key].append(ship_id)
    return grouped

def get_deploy_coordinate(ships: dict,
                          path: list | None,
                          heading: float | None,
                          target_list: list,
                          type_: str,
                          r:int | float,
                          base_line = BASE_LINE['diaoyu_points'],
                          default_gap:float = 6,
                          ):
    assign_result = assign_ships_to_targets(ships, target_list)
    grouped_result = group_ships_by_target(assign_result)

    result_list = []
    # ✅ 修复：必须用 .items()
    for k, v in grouped_result.items():
        # ✅ 修复：字典推导式错误
        groped_ship = {m: ships[m] for m in v}
        deploy_coords, angle, assignment = deploy_coordinate(
            ships=groped_ship,
            path=path,
            heading=heading,
            coordinate=list(k),  # 转回 list 兼容原函数
            default_gap=default_gap,
            base_line=base_line,
            r=r,
            type_=type_
        )
        result_list.append([deploy_coords, angle, assignment])

    return result_list


if __name__ == '__main__':
    # 示例1：基本使用
    ships = {
        'ship_001': (122.5, 25.3),
        'ship_002': (122.6, 25.4),
        'ship_003': (122.7, 25.5)
    }

    enemy_coordinate = [123.0, 25.8]  # 敌方船只坐标
    enemy_heading = 45.0  # 敌方船只航向（度）

    # 调用部署坐标计算函数
    deploy_result  = get_deploy_coordinate(
        ships=ships,
        path=None,  # 暂无路径信息
        heading=enemy_heading,
        target_list=[enemy_coordinate],
        r = 20,
        type_= "hidden"
    )


    print("船只分配结果:", deploy_result )

    # 示例2：使用路径信息
    ships = {
        'ship_A': (122.0, 25.0),
        'ship_B': (122.1, 25.1),
        'ship_C': (122.2, 25.2),
        'ship_D': (122.3, 25.3)
    }

    enemy_path = [
        [123.0, 25.8],
        [123.1, 25.9],
        [123.2, 26.0],
        [123.3, 26.1],
        [123.47, 25.74]
    ]

    deploy_result  = get_deploy_coordinate(
        ships=ships,
        path=enemy_path,  # 提供敌方路径
        heading=None,  # 不使用航向信息
        target_list=[enemy_path[0]],  # 使用路径起点作为当前位置
        default_gap=8.0,  # 自定义部署间隔
        r = 20,
        type_ = "hidden"
    )


    print(f"分配结果: {deploy_result }")
