import matplotlib.pyplot as plt
import numpy as np
WIND_WAVE_HEIGHT = 1


def plot_wind_wave_grid(grid, grid_meta, figsize=(12, 8), cmap_name='viridis',
                        vmin=None, vmax=None, title="Wind Wave Height Grid"):
    """
    绘制带有浪高信息的网格图，只显示有浪高的格子

    :param grid: 二维网格列表，每个元素包含'wind_wave_height'字段
    :param grid_meta: 网格元数据字典，包含经纬度范围、分辨率等信息
    :param figsize: 图像大小，默认(12, 8)
    :param cmap_name: 颜色映射名称，默认'viridis'
    :param vmin: 颜色映射最小值
    :param vmax: 颜色映射最大值
    :param title: 图表标题
    """

    # 提取浪高数据
    rows = grid_meta['rows']
    cols = grid_meta['cols']

    # 创建浪高矩阵，没有浪高的位置设为NaN
    wave_matrix = np.full((rows, cols), np.nan)

    for i in range(rows):
        for j in range(cols):
            wave_matrix[i, j] = grid[i][j][WIND_WAVE_HEIGHT]

    # 获取有效浪高数据用于确定颜色范围
    valid_wave_values = wave_matrix[~np.isnan(wave_matrix)]

    if len(valid_wave_values) == 0:
        print("警告: 没有找到有效的浪高数据")
        return

    if vmin is None:
        vmin = np.min(valid_wave_values)
    if vmax is None:
        vmax = np.max(valid_wave_values)

    # 创建图形
    fig, ax = plt.subplots(figsize=figsize)

    # 创建自定义颜色映射，将NaN值设为透明
    cmap = plt.get_cmap(cmap_name)

    # 创建掩码数组，只显示有浪高的格子
    masked_wave = np.ma.masked_where(np.isnan(wave_matrix), wave_matrix)

    # 绘制热力图
    im = ax.imshow(masked_wave,
                   cmap=cmap,
                   vmin=vmin,
                   vmax=vmax,
                   origin='lower',  # 使行索引从底部开始
                   extent=(grid_meta['min_lon'], grid_meta['max_lon'],
                           grid_meta['min_lat'], grid_meta['max_lat']),
                   aspect='auto',
                   alpha=0.8)

    # 添加网格线
    lon_ticks = np.arange(grid_meta['min_lon'], grid_meta['max_lon'] + grid_meta['resolution_deg'],
                          grid_meta['resolution_deg'])
    lat_ticks = np.arange(grid_meta['min_lat'], grid_meta['max_lat'] + grid_meta['resolution_deg'],
                          grid_meta['resolution_deg'])

    ax.set_xticks(lon_ticks)
    ax.set_yticks(lat_ticks)
    ax.grid(True, alpha=0.3)

    # 添加颜色条
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label('Wind Wave Height (m)', rotation=270, labelpad=20)

    # 设置标签和标题
    ax.set_xlabel('Longitude (°)')
    ax.set_ylabel('Latitude (°)')
    ax.set_title(title)

    # 设置刻度格式
    ax.tick_params(axis='x', rotation=45)

    plt.tight_layout()
    plt.show()

    # 打印统计信息
    print(f"浪高数据统计:")
    print(f"  有效格子数量: {len(valid_wave_values)}")
    print(f"  浪高范围: {vmin:.2f} - {vmax:.2f} m")
    print(f"  平均浪高: {np.mean(valid_wave_values):.2f} m")
    print(f"  最大浪高: {np.max(valid_wave_values):.2f} m")
    print(f"  最小浪高: {np.min(valid_wave_values):.2f} m")


# 使用示例
if __name__ == "__main__":
    import json
    from function.settings import GRID_SAVE_PATH
    with open(GRID_SAVE_PATH) as f:
        data = json.load(f)

    full_grid = data['full_grid']
    land_grid = data['land_grid']
    grid_meta = data['grid_meta']


    plot_wind_wave_grid(full_grid, grid_meta)