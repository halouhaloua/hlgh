import heapq
import math
import time

import geopandas as gpd
from function import settings

from matplotlib import pyplot as plt
from typing import List, Tuple, Dict
from function.tools import calculate_distance
from function.settings import idx

COST = idx['cost']
WIND_WAVE_HEIGHT = idx['wind_wave_height']
LON = idx['lon']
LAT = idx['lat']

class PathFinder:

    DIRECTIONS = [
        (-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
        (-1, -1, 1.414), (-1, 1, 1.414), (1, -1, 1.414), (1, 1, 1.414)
    ]

    def __init__(self, grid: List[List[Dict]], grid_meta: dict):
        """
        初始化路径规划器（基于度数网格）
        """
        self.rank = 10.0
        self.tons = None
        self.default_rank = 10.0

        self.grid = grid
        self.grid_meta = grid_meta
        self.rows = grid_meta['rows']
        self.cols = grid_meta['cols']

        # 基于度数的参数
        self.resolution_deg = grid_meta['resolution_deg']
        self.min_lon = grid_meta['min_lon']
        self.max_lon = grid_meta['max_lon']
        self.min_lat = grid_meta['min_lat']
        self.max_lat = grid_meta['max_lat']

        # 经纬度到网格索引的映射函数
        # self.lon_to_col = lambda lon: int((lon - self.min_lon) // self.resolution_deg)
        # self.lat_to_row = lambda lat: int((lat - self.min_lat) // self.resolution_deg)
        # self.col_to_lon = lambda col: self.min_lon + col * self.resolution_deg
        # self.row_to_lat = lambda row: self.min_lat + row * self.resolution_deg

        self.detail = {}


    def get_index(self, coordinate: Tuple[float, float]) -> Tuple[int, int]:
        """使用经纬度直接计算索引（无需投影）"""
        lon, lat = coordinate
        # 直接使用网格元数据中的映射函数
        j = int((lon - self.min_lon) // self.resolution_deg)
        i = int((lat - self.min_lat) // self.resolution_deg)
        # 边界保护
        j = max(0, min(j, self.cols - 1))
        i = max(0, min(i, self.rows - 1))
        return i, j

    def dijkstra(self, start: Tuple[int, int], end: Tuple[int, int], method="A_star") -> List[Tuple[int, int]]:
        """使用Dijkstra算法生成初始路径（赋予超高代价而非跳过）"""
        dist = [[float('inf')] * self.cols for _ in range(self.rows)]
        dist[start[0]][start[1]] = 0
        heap = [(0, start)]
        visited = set()
        parent = {}

        # 定义超高代价
        WAVE_PENALTY = 9999999999999  # 风浪超高代价
        
        if method == 'A_star':
            while heap:
                current_cost, (x, y) = heapq.heappop(heap)
                if (x, y) == end:
                    break
                if (x, y) in visited:
                    continue
                visited.add((x, y))
    
                for dx, dy, d_cost in PathFinder.DIRECTIONS:
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < self.rows and 0 <= ny < self.cols:
                        # 计算基础代价
                        base_cost = self.grid[nx][ny][COST]
                        # 检查风浪高度限制，给予相应惩罚
                        wave_penalty = 0
                        if self.grid[nx][ny][WIND_WAVE_HEIGHT] > self.rank:
                            wave_penalty = WAVE_PENALTY  # 赋予超高代价
                        
                        # 启发式代价
                        heuristic_cost = math.hypot(nx - end[0], ny - end[1])
                        # 计算移动代价
                        total_cost = base_cost * d_cost + wave_penalty + heuristic_cost
    
                        new_cost = current_cost + total_cost
                        if new_cost < dist[nx][ny]:
                            dist[nx][ny] = new_cost
                            parent[(nx, ny)] = (x, y)
                            heapq.heappush(heap, (new_cost, (nx, ny)))
        else:
            while heap:
                current_cost, (x, y) = heapq.heappop(heap)
                if (x, y) == end:
                    break
                if (x, y) in visited:
                    continue
                visited.add((x, y))

                for dx, dy, d_cost in PathFinder.DIRECTIONS:
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < self.rows and 0 <= ny < self.cols:
                        # 计算基础代价
                        base_cost = self.grid[nx][ny][COST]
                        # 检查风浪高度限制，给予相应惩罚
                        wave_penalty = 0
                        if self.grid[nx][ny][WIND_WAVE_HEIGHT] > self.rank:
                            wave_penalty = WAVE_PENALTY  # 赋予超高代价

                        # 计算移动代价
                        total_cost = base_cost * d_cost + wave_penalty

                        new_cost = current_cost + total_cost
                        if new_cost < dist[nx][ny]:
                            dist[nx][ny] = new_cost
                            parent[(nx, ny)] = (x, y)
                            heapq.heappush(heap, (new_cost, (nx, ny)))

        # 回溯路径
        path = []
        x, y = end
        while (x, y) != start:
            path.append([x, y])
            x, y = parent.get((x, y), (start[0], start[1]))
            if (x, y) == (start[0], start[1]):  # 避免无限循环
                break
        if path:  # 如果找到了路径
            path.append(start)
        return path[::-1] if path else []  # 正序返回，如果没有路径则返回空列表

    # --------------------- 超覆盖直线生成器（不变）---------------------
    @staticmethod
    def supercover_line(x0: int, y0: int, x1: int, y1: int) -> List[Tuple[int, int]]:
        """改进的超覆盖直线：基于 Bresenham + 对角补全"""
        if x0 == x1 and y0 == y1:
            return [(x0, y0)]

        points = set()
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        x, y = x0, y0

        while True:
            points.add((x, y))
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x += sx
            if e2 < dx:
                err += dx
                y += sy

        # 补全对角线穿过的额外格子
        points_list = sorted(points)
        for i in range(len(points_list) - 1):
            x_a, y_a = points_list[i]
            x_b, y_b = points_list[i + 1]
            if abs(x_b - x_a) == 1 and abs(y_b - y_a) == 1:
                # 对角相邻，说明直线穿过它们的公共角，需添加另外两个邻格
                points.add((x_a, y_b))
                points.add((x_b, y_a))

        return sorted(points)

    # --------------------- 使用超覆盖的路径段可行性检查 ---------------------
    # 修改路径优化方法，确保风浪检查
    def is_path_segment_feasible(self, q_start: Tuple[float, float], q_end: Tuple[float, float], G) -> bool:
        """
        使用超覆盖直线检查路径段是否可行，包含风浪检查
        """
        # 转为整数网格索引（四舍五入）
        x0, y0 = int(round(q_start[0])), int(round(q_start[1]))
        x1, y1 = int(round(q_end[0])), int(round(q_end[1]))

        # 边界检查
        rows, cols = len(G), len(G[0]) if G else 0
        if not (0 <= x0 < rows and 0 <= y0 < cols and 0 <= x1 < rows and 0 <= y1 < cols):
            return False

        # 生成超覆盖路径
        try:
            line_points = self.supercover_line(x0, y0, x1, y1)
        except Exception:
            return False

        # 检查每个点
        for x, y in line_points:
            if not (0 <= x < rows and 0 <= y < cols):
                return False

            # 检查风浪高度
            if G[x][y][WIND_WAVE_HEIGHT]  > self.rank:
                return False

            if G[x][y][COST] > 999:
                return False


        return True

    # --------------------- 检查路段是否可行 ---------------------
    def reduce_path(self, Q, G):
        """合并可行路径段，使用超覆盖检查
            Q 原始路径
            G 网格
        """
        if not Q:
            return []

        reduced = [Q[0]]
        i = 0
        n = len(Q)

        while i < n - 1:
            j = n - 1
            found = False
            while j > i:
                if self.is_path_segment_feasible(Q[i], Q[j], G):
                    reduced.append(Q[j])
                    i = j
                    found = True
                    break
                j -= 1
            if not found:
                i += 1
                if i < n:
                    reduced.append(Q[i])
        return reduced

    def convey_to_lon_lat(self, path_indices: List[Tuple[int, int]]) -> List[Tuple[float, float]]:
        """将网格索引转换为经纬度坐标（网格中心点）"""
        lon_lat_path = []
        for i, j in path_indices:
            # 计算网格中心的经纬度
            lon_center = self.min_lon + (j + 0.5) * self.resolution_deg  # j + 0.5 表示中心
            lat_center = self.min_lat + (i + 0.5) * self.resolution_deg  # i + 0.5 表示中心
            lon_lat_path.append((lon_center, lat_center))
        return lon_lat_path

    @staticmethod
    def degrees_to_radians(degrees):
        """将角度转换为弧度"""
        return degrees * math.pi / 180.0


    @staticmethod
    def calculate_distance(coor1: Tuple[float, float], coor2: Tuple[float, float]) -> float:
        """
        计算地球表面两点间的距离（Haversine公式）
        """
        distance = calculate_distance(coor1, coor2, 'km')
        return distance

    def calculate_total_path_distance(self, path: List[Tuple[float, float]], speed: float) -> Tuple[Dict, float]:
        total_distance = 0.0

        # 遍历路径中的每一段
        for i in range(len(path) - 1):
            point1 = path[i]
            point2 = path[i + 1]
            # 计算相邻两点之间的距离
            segment_distance = self.calculate_distance(point1, point2)
            total_distance += segment_distance
            x1, y1 = point1
            x2, y2 = point2
            self.detail[f"段 {i + 1}:({x1:.2f}, {y1:.2f}) -> ({x2:.2f}, {y2:.2f})"] = f"{segment_distance:.2f} km"

        self.detail['total_distance'] = total_distance
        cost_time = total_distance / speed if speed else None
        return self.detail, cost_time

    def visualize(self,
                  path1: List[Tuple[float, float]],
                  path2: List[Tuple[float, float]],
                  start: Tuple[float, float],
                  end: Tuple[float, float],
                  point_obstacles: list = None,
                  title: str = "船舶路径规划可视化（度数网格）"):
        """
        集成高质量网格可视化的路径展示（适配度数网格）
        """
        gdf = gpd.read_file(settings.GEOJSON_PATH)
        land_area = gdf[gdf['OBJL'] == 71]['geometry']  # 陆地面积 区域多边形

        # 2. 绘图
        fig, ax = plt.subplots(1, 1, figsize=(7, 9))

        if not land_area.empty:
            land_area.boundary.plot(ax=ax, color='black', linewidth=0.8)

        # 3. 绘制路径
        if path1:
            lons, lats = zip(*path1)
            ax.plot(lons, lats, '--', color='blue', linewidth=2, alpha=0.8, label='优化路径')
        if path2:
            lons, lats = zip(*path2)
            ax.plot(lons, lats, '-.', color='green', linewidth=2.5, alpha=0.9, label='初始路径')
            ax.scatter(lons, lats, c='green', s=30, alpha=0.9)

        # 4. 起点终点
        ax.scatter([start[0]], [start[1]], c='lime', s=120, marker='o', edgecolors='black', label='起点')
        ax.scatter([end[0]], [end[1]], c='red', s=150, marker='*', edgecolors='black', label='终点')

        # 5. 点障碍
        if point_obstacles:
            obs_lons, obs_lats = zip(*point_obstacles)
            ax.scatter(obs_lons, obs_lats, color='red', s=40, marker='x', label='点障碍')

        # 6. 设置范围和标签
        ax.set_xlim(self.min_lon, self.max_lon)
        ax.set_ylim(self.min_lat, self.max_lat)
        ax.set_xlabel("经度 (Longitude)")
        ax.set_ylabel("纬度 (Latitude)")
        ax.set_title(title, fontsize=14)
        ax.grid(True, linestyle='--', alpha=0.3)
        ax.legend()

        plt.tight_layout()
        plt.show()

    # 在路径查找方法中添加验证
    def find_path(self, start: Tuple[float, float], end: Tuple[float, float],
                  tons: float = None, method: str = "A_star") -> tuple[
        list[tuple[float, float]], list[tuple[float, float]]]:
        # 存储吨位信息
        self.tons = tons
        self.rank = self._get_rank(tons)

        # 坐标转换
        start_index = self.get_index(start)
        end_index = self.get_index(end)

        # 生成初始路径（已在Dijkstra中考虑风浪）
        initial_path = self.dijkstra(start_index, end_index, method=method)

        if not initial_path:
            print(f"警告：无法找到从 {start} 到 {end} 的安全路径")
            return [], []

        # 路径简化（也考虑风浪）
        a = time.time()
        reduced_path_indices = self.reduce_path(initial_path, self.grid)
        print(f'路径简化时间{time.time()-a}')
        # 转换为经纬度
        dijkstra_path_lon_lat = self.convey_to_lon_lat(reduced_path_indices)
        optimized_path = [start] + [list(seg) for seg in dijkstra_path_lon_lat[1:-1]] + [end]

        # 验证最终路径的安全性
        if not self.validate_final_path(optimized_path, tons):
            print("警告：最终路径可能包含不安全区域")

        return optimized_path, self.convey_to_lon_lat(initial_path)

    def validate_final_path(self, path_lon_lat: List[Tuple[float, float]], tons: float) -> bool:
        """验证最终路径是否安全"""
        if not tons:
            return True

        # 检查路径上每个点
        for lon, lat in path_lon_lat:
            i, j = self.get_index((lon, lat))
            if 0 <= i < self.rows and 0 <= j < self.cols:
                cell = self.grid[i][j]
                if cell[WIND_WAVE_HEIGHT] > self.rank:
                    return False
        return True

    @staticmethod
    def _get_rank(tons):
        if tons:
            for wave_height, ton_list in settings.TONS.items():
                if ton_list[0] < tons < ton_list[1]:
                    rank = float(wave_height)
                    return rank
        return 10

if __name__ == '__main__':
    import json
    from function.settings import GRID_SAVE_PATH
    with open(GRID_SAVE_PATH) as f:
        data = json.load(f)

    land_grid = data['grid']
    grid_meta = data['grid_meta']

    planner = PathFinder(land_grid, grid_meta)
    t1 = time.time()
    path1, path2 = planner.find_path((124.9738, 25.7763),(124.1184, 29.57515),0,
                                     method="A_star")
    t2 = time.time()
    print(f"规划时间{t2-t1}")
    planner.visualize(path1, path2, (124.9738, 25.7763),(124.1184, 29.57515))
