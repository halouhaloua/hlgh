from pathlib import Path
from function import settings
import json



def load_wind_wave_contour_data(file_path):
    """
    从文件加载海浪等值线数据

    :param file_path: 文件路径
    :return: 解析后的数据列表
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data


def process_wave_height(path):
    # 加载等值线
    folder_path = Path(path)

    # 匹配所有等值线数据
    contour_files = list(folder_path.glob("*contour.gis_data"))
    print(f"Found {len(contour_files)} contour files:")

    # 将数据放在一个列表里
    counter_file = []
    for f in contour_files:
        data = load_wind_wave_contour_data(f)
        counter_file.extend(data)

    print(f'加载到{len(counter_file)}片浪高区域')

    return counter_file

# 浪高数据路径
path = settings.WAVES_HEIGHT_PATH
wave_height = process_wave_height(path)
