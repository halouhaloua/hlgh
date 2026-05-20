import math
from function import tools
# 导入路径规划函数
from function.path_plan.plan_multi_leg_path import plan_multi_leg_path
from function.patrol.patrol_planner import find_closest_point_on_path



def rotate_point_around_a(point_a, point_b, angle_deg):
    """
    计算点B绕点A旋转指定角度后的新坐标

    参数：
        point_a: 旋转中心点A，格式为 (x_a, y_a)
        point_b: 待旋转的点B，格式为 (x_b, y_b)
        angle_deg: 旋转角度（度数），逆时针为正，顺时针为负

    返回：
        new_point_b: 旋转后的新点B'坐标 (x_b', y_b')
    """
    # 1. 提取坐标
    x_a, y_a = point_a
    x_b, y_b = point_b

    # 2. 将角度转换为弧度（三角函数需用弧度）
    angle_rad = math.radians(angle_deg)

    # 3. 计算点B相对于点A的偏移量（平移：让A成为原点）
    dx = x_b - x_a
    dy = y_b - y_a

    # 4. 应用旋转矩阵（核心公式）
    # 旋转矩阵：[cosθ, -sinθ]   [dx]
    #           [sinθ,  cosθ] * [dy]
    dx_rotated = dx * math.cos(angle_rad) - dy * math.sin(angle_rad)
    dy_rotated = dx * math.sin(angle_rad) + dy * math.cos(angle_rad)

    # 5. 平移回原坐标系（加上A点坐标）
    x_b_new = x_a + dx_rotated
    y_b_new = y_a + dy_rotated

    return round(x_b_new, 2), round(y_b_new, 2)  # 保留2位小数，便于查看


class ShipPathPredictor:
    """
    船舶路径预测器

    假设：
    1. 所有航向都是对地航向(COG)
    2. 对地航向不能突变，需要考虑转弯半径
    3. 不考虑环境气象影响
    4. 地球表面近似为平面（适合短距离预测）
    """

    def __init__(self, heading: float,  # 朝向
                 speed: float,  # 速度
                 position: list,  # 位置
                 destination_zone: list,  # 目标区域
                 history_data: list = None,  # 历史数据
                 ):

        self.heading = heading  # 船只朝向
        self.speed = speed  # 船只速度
        self.position = position  # 船只位置

        self.destination_zone = destination_zone  # 基线围成 目标区域
        self.destination = self.calculate_destination(destination_zone)  # 根据基线计算目标点位

        # 计算船只到目标的方位角（注意：这里应该是从当前位置到目标的方位角）
        self.bearing = tools.calculate_bearing(self.destination, self.position)

        # # 根据历史数据计算热门点位
        # self.history_data = history_data
        # if self.history_data is not None:
        #     self.history_data_cluster()

    # 根据基线计算目标点位
    def calculate_destination(self, base_line: list) -> list:
        # lon = sum([i[0] for i in base_line]) / len(base_line)
        # lat = sum([i[1] for i in base_line]) / len(base_line)
        dest = find_closest_point_on_path(self.position, base_line)

        return dest['closest_point']

    # # 根据历史数据推测热点区域中心点作为前往某地区的目的地
    # @staticmethod
    # def history_data_cluster():
    #     return 0

    # 计算当前朝向是否与目标差距过大
    @staticmethod
    def if_deviation(heading, bearing, threshold=10):
        # 处理角度跨越0/360的情况
        diff = abs(heading - bearing)
        if diff > 180:
            diff = 360 - diff

        return diff <= threshold

    def calcul_turning_circle(self):
        # 计算沿当前方向前行 1 海里的位置
        point = tools.calculate_new_position_geopy(self.position[0], self.position[1], self.heading, 1)
        center_90 = rotate_point_around_a(self.position, point, 90)
        center_270 = rotate_point_around_a(self.position, point, 270)

        distance_90 = tools.calculate_distance(self.position, center_90)  # 比较当前位置到圆心的距离
        distance_270 = tools.calculate_distance(self.position, center_270)  # 比较当前位置到圆心的距离

        if distance_90 < distance_270:
            return center_90
        else:
            return center_270

    # 计算转向后在转向半径圆上的位置
    def get_point_after_turning(self):
        center = self.calcul_turning_circle()

        # 计算当前位置到圆心的距离作为半径
        radius = tools.calculate_distance(self.position, center)

        # 计算转向圆
        circle_points = tools.points_on_radius_circle([center[0], center[1]], radius, num_points=36)

        # 计算距圆上最近的点
        dis = 999999999
        coordinate = None
        for p in circle_points:
            d = tools.calculate_distance(p, (self.position[0], self.position[1]))
            if d < dis:
                dis = d
                coordinate = p

        if self.if_deviation(self.heading, self.bearing):
            # 如果当前朝向已经接近目标，则不需要转向
            return {
                'turning_point': self.position,
                'turning_path': [],
            }
        else:
            # 需要转向，寻找合适的转向点
            for i in range(len(circle_points)):
                point_before = circle_points[i]  # 圆上当前点
                next_idx = (i + 1) % len(circle_points)  # 循环索引
                point_after = circle_points[next_idx]  # 圆上下一个点

                # 计算在当前点的切线方向（即船舶朝向）
                heading_at_point = tools.calculate_bearing(point_before, point_after)

                # 计算从当前点到目标的方位角
                bearing_to_target = tools.calculate_bearing(point_before, self.destination)

                if self.if_deviation(heading_at_point, bearing_to_target):  # 当速度方向朝向目标时
                    coordinate_idx = circle_points.index(coordinate)
                    # 重新排列圆上的点，以最近点为起点
                    new_circle_point = circle_points[coordinate_idx:] + circle_points[:coordinate_idx]

                    # 找到满足条件的转向点在新序列中的位置
                    target_point_idx = new_circle_point.index(point_before)

                    # 构建转向路径
                    turning_path = new_circle_point[:target_point_idx + 1]

                    detail = {
                        'turning_point': point_before,
                        'turning_path': turning_path,
                    }

                    return detail

        return {
            'turning_point': self.position,
            'turning_path': [],
        }

    # 计算到目标的路径
    def predict_path(self):
        turning_detail = self.get_point_after_turning()
        turned_point = turning_detail['turning_point']  # 转弯后的点
        turning_path = turning_detail['turning_path']  # 转弯时圆弧路径

        # 使用路径规划函数计算完成转向后的点到目标点的路径
        path_after_turning = plan_multi_leg_path(
            start=turned_point,
            end=self.destination,
            waypoints=[],
            speed=self.speed,
        )

        full_path = turning_path + path_after_turning['full_path']

        distance = 0
        for i in range(len(full_path) - 1):
            dis = tools.calculate_distance(full_path[i], full_path[i + 1], 'nmi')
            distance += dis

        # 修正：避免除零错误，且逻辑应为：时间 = 距离 / 速度
        if self.speed > 0:
            cost_time = distance / self.speed
        else:
            cost_time = float('inf')  # 如果速度为0，时间无限大

        return {
            'full_path': full_path,
            'cost_time': cost_time,
        }


# ---------------------- 测试示例 ----------------------
if __name__ == "__main__":
    # 添加测试代码
    predictor = ShipPathPredictor(
        heading=45.0,  # 航向45度
        speed=20.0,  # 速度10节
        position=[120.0, 30.0],  # 当前位置
        destination_zone=[[120.1, 30.1], [120.2, 30.1], [120.2, 30.2], [120.1, 30.2]]  # 目标区域
    )

    result = predictor.predict_path()
    print("Full Path:", result['full_path'])
    print("Cost Time:", result['cost_time'])