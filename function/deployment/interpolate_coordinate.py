import numpy as np

def interpolate_coords(coords, num_points=None, interval=None):
    """
    对[经度, 纬度]坐标列表进行线性插值，生成等间距的插值点

    参数说明：
    coords: list[list[float]] - 原始坐标列表，格式为 [[lon1, lat1], [lon2, lat2], ..., [lonN, latN]]
    num_points: int | None - 插值后总的坐标点数（包含原始点），与interval二选一，优先使用num_points
    interval: float | None - 插值点之间的弧长间隔（单位：度，如0.01表示每0.01度插一个点）

    返回值：
    interpolated_coords: list[list[float]] - 插值后的坐标列表，格式同输入

    异常处理：
    - 原始坐标点数<2时抛出 ValueError
    - 未指定num_points和interval时抛出 ValueError
    """
    # 输入校验
    if len(coords) < 2:
        raise ValueError("原始坐标列表至少需要2个点才能进行插值")
    if num_points is None and interval is None:
        raise ValueError("必须指定num_points（总点数）或interval（插值间隔）")

    # 将原始坐标转换为numpy数组（方便计算）
    coords_np = np.array(coords)
    lons = coords_np[:, 0]  # 提取所有经度
    lats = coords_np[:, 1]  # 提取所有纬度

    # 计算原始坐标点之间的累计距离（按弧长，单位：度）
    # 步骤1：计算相邻点的经纬度差值
    delta_lon = np.diff(lons)
    delta_lat = np.diff(lats)
    # 步骤2：计算相邻点的弧长（欧氏距离近似，适用于小范围坐标）
    segment_lengths = np.sqrt(delta_lon ** 2 + delta_lat ** 2)
    # 步骤3：累计距离（从第一个点到每个点的总距离）
    cumulative_dist = np.concatenate([[0], np.cumsum(segment_lengths)])
    total_length = cumulative_dist[-1]  # 总弧长

    # 确定插值的目标距离点
    if num_points is not None:
        # 按总点数生成等间距的距离点
        target_dists = np.linspace(0, total_length, num_points)
    else:
        # 按间隔生成距离点（确保覆盖总长度）
        target_dists = np.arange(0, total_length + interval, interval)

    # 对经度、纬度分别进行线性插值
    interpolated_lons = np.interp(target_dists, cumulative_dist, lons)
    interpolated_lats = np.interp(target_dists, cumulative_dist, lats)

    # 合并为[lon, lat]格式并转换为列表
    interpolated_coords = np.column_stack([interpolated_lons, interpolated_lats]).tolist()

    return interpolated_coords

