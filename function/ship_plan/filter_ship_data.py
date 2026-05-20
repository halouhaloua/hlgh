from pprint import pprint

import pandas as pd
from sqlalchemy import create_engine
from function.settings import DatabaseConfig
from pydantic import BaseModel
import numpy as np


# 加载数据库
def data_loader():
    # 创建数据库连接引擎
    engine = create_engine(DatabaseConfig.get_sqlalchemy_uri())

    # 读取中国海警船只数据
    df = pd.read_sql(f"SELECT * FROM {DatabaseConfig.TABLE} WHERE operator_service = '中国海警'", con=engine)

    return df

# === 数据清洗：字符串转数值并去除空值 ===
def clean_vessel_data(df):
    """
    清洗船只数据，将经纬度转换为数值类型，去除无效数据
    """
    df_cleaned = df.copy()
    df_cleaned['displacement_full'] = df_cleaned['displacement_full'].str[:-1]

    # 将经纬度转为数值类型，无效值转为NaN
    df_cleaned['lon'] = pd.to_numeric(df_cleaned['lon'], errors='coerce')
    df_cleaned['lat'] = pd.to_numeric(df_cleaned['lat'], errors='coerce')

    # 如果排水量字段存在，也转为数值类型
    if 'displacement_full' in df_cleaned.columns:
        df_cleaned['displacement_full'] = pd.to_numeric(df_cleaned['displacement_full'], errors='coerce')
        df_cleaned['displacement_full'] = df_cleaned['displacement_full'].fillna(0)

    # 去除经纬度为空值的记录
    df_cleaned = df_cleaned.dropna(subset=['lon', 'lat'])

    print(f"原始数据行数: {len(df)}")
    print(f"清洗后数据行数: {len(df_cleaned)}")
    print(f"删除了 {len(df) - len(df_cleaned)} 条无效数据（经纬度为空或非数值）")

    return df_cleaned


# 执行数据清洗
df = clean_vessel_data(data_loader())


# 船只的具体要求
class Vessel(BaseModel):
    geq_tons: float = 0.0
    self_sustain: float = 0.0  # 自持力
    num: int = 0  # 数量


# 船只的配置
class Equipment(BaseModel):
    command_ship: Vessel = None  # 指挥舰
    law_enforce_boat: Vessel = None  # 执法艇
    patrol_boat: Vessel = None  # 巡逻舰
    rescue_ship: Vessel = None  # 救援艇
    rescue_boat: Vessel = None  # 大型救援船
    frigate: Vessel = None  # 护卫舰
    drag_ship: Vessel = None  # 拖船


type_map = {
    "command_ship": "指挥舰",
    "law_enforce_boat": "执法艇",
    "patrol_boat": "巡逻舰",
    "rescue_ship": "救援艇",
    "rescue_boat": "大型救援船",
    "frigate": "护卫舰",
    "drag_ship": "拖船"
}

# 逆映射：中文 → 字段名（用于匹配df['type']）
chinese_to_field = {v: k for k, v in type_map.items()}


# 向量化计算距离
def haversine_distance(lon1, lat1, lon2, lat2):
    lon1, lat1, lon2, lat2 = map(np.radians, [lon1, lat1, lon2, lat2])
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    c = 2 * np.arcsin(np.sqrt(a))
    r = 6371  # 地球半径（公里）
    return c * r


# 场景定义
class Cases:
    normal_patrol = Equipment(command_ship=Vessel(num=1), patrol_boat=Vessel(num=3))
    law_enforce_raid = Equipment(command_ship=Vessel(num=1), law_enforce_boat=Vessel(num=1), patrol_boat=Vessel(num=1))
    rescue_cooperation = Equipment(rescue_ship=Vessel(num=1, geq_tons=3000), frigate=Vessel(num=2),
                                   drag_ship=Vessel(num=1))
    joint_control = Equipment(command_ship=Vessel(num=1), frigate=Vessel(num=2), law_enforce_boat=Vessel(num=1),
                              patrol_boat=Vessel(num=1))
    urgent_handle = Equipment(command_ship=Vessel(num=1), law_enforce_boat=Vessel(num=2), rescue_boat=Vessel(num=1))


def generate_case_description(case: Equipment) -> str:
    parts = []
    for field, vessel in case.model_dump().items():
        if vessel and vessel['num'] > 0:
            name = type_map.get(field, field)
            desc = f"{name}×{vessel['num']}"
            if vessel.get('geq_tons', 0) > 0:
                desc += f"（≥{vessel['geq_tons']}吨）"
            parts.append(desc)
    if not parts:
        return "无船只需求"
    return "、".join(parts)


def generate_case_scenario(case: Equipment) -> str:
    """场景描述"""
    scenario_map = {
        "normal_patrol": "常态巡逻群：赴钓鱼岛巡航",
        "law_enforce_raid": "常态海上执法突击群：临时海上检查，应对不配合船只民船",
        "rescue_cooperation": "救援协同群：远海海上营救落水人员等，保障安全稳定",
        "joint_control": "联合管控：海域管制，需要武力威慑管制",
        "urgent_handle": "应急处置：近海小规模船只冲突，民船"
    }

    # 根据传入的case对象找到对应的场景名称
    for attr_name in dir(Cases):
        if not attr_name.startswith('_'):
            scenario = getattr(Cases, attr_name)
            if scenario == case:
                return scenario_map.get(attr_name, "未知场景")
    return "未知场景"


def select_vessel(df, case: Equipment, target_longitude: float, target_latitude: float):
    """
    根据场景需求，从船只数据中按类型和距离筛选所需数量的船只。

    返回:
        result: 包含需求描述、场景描述、船只结果的字典
    """
    if df.empty:
        return {
            "requirement_description": "数据为空",
            "scenario_description": generate_case_scenario(case),
            "selected_ships": []
        }

    selected_dfs = []
    requirement_description = generate_case_description(case)
    scenario_description = generate_case_scenario(case)

    # 遍历每种需要的船只类型
    for field_name, vessel_dict in case.model_dump().items():
        if not vessel_dict or vessel_dict['num'] <= 0:
            continue

        chinese_name = type_map.get(field_name, field_name)
        required_num = vessel_dict['num']
        min_tons = vessel_dict.get('geq_tons', 0)

        # 过滤该类型船只
        type_mask = df['type'].str.contains(chinese_name, case=False, na=False)
        type_df = df[type_mask].copy()

        if type_df.empty:
            print(f"警告: 未找到类型为 '{chinese_name}' 的船只")
            continue

        # 如果有吨位要求，则进一步过滤
        if min_tons > 0 and 'displacement_full' in type_df.columns:
            type_df = type_df[type_df['displacement_full'] >= min_tons]
            if type_df.empty:
                print(f"警告: 未找到满足吨位要求（≥{min_tons}吨）的'{chinese_name}'船只")
                continue

        # 计算距离
        type_df['distance_to_target'] = haversine_distance(
            type_df['lon'].values,
            type_df['lat'].values,
            target_longitude,
            target_latitude
        )

        # 按距离升序排序并取前N艘
        type_df = type_df.nsmallest(required_num, 'distance_to_target')

        # 如果找到的数量少于需求，给出警告
        if len(type_df) < required_num:
            print(f"警告: 需要{required_num}艘{chinese_name}，但只找到{len(type_df)}艘")

        selected_dfs.append(type_df)

    # 合并所有选中的船只
    final_df = pd.concat(selected_dfs, ignore_index=True) if selected_dfs else df.iloc[0:0].copy()

    # 将DataFrame转换为字典列表格式
    if not final_df.empty:
        selected_ships = final_df[['name', 'type', 'displacement_full', 'lon', 'lat', 'distance_to_target']].to_dict(
            'records')
    else:
        selected_ships = []

    return {
        "requirement_description": requirement_description,
        "scenario_description": scenario_description,
        "selected_ships": selected_ships,
        # "deterrence_score": None,
        # "agility_score": None
    }


if __name__ == "__main__":
    # 示例调用
    result = select_vessel(df, Cases.normal_patrol, 121.850000, 39.033333)
    pprint(result)

    print("返回结果:")
    print(f"需求描述: {result['requirement_description']}")
    print(f"场景描述: {result['scenario_description']}")
    print(f"选出的船只数量: {len(result['selected_ships'])}")
    print("船只详情:")
    for i, ship in enumerate(result['selected_ships'], 1):
        print(f"  {i}. {ship}")