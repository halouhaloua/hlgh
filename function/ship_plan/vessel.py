import numpy as np
from typing import List, Tuple, Optional, Dict, Any

# ================================
# 1. 舰艇类（支持真实参数输入）
# 专门用于驱逐外来船只任务场景
# ================================
class Vessel:
    def __init__(self, name: str, displacement_tons: float,
                 draft_m: float = 5.0,                     # 吃水深度（米）- 默认中型舰艇典型值
                 length_m: float = 120.0,                  # 舰艇长度（米）- 默认值适用于大型海警船/护卫舰
                 beam_m: float = 15.0,                     # 舰艇宽度（米）- 影响稳性与甲板作业空间
                 gm_m: float = 1.2,                        # 初稳性高度（米）- 稳性指标，越大越稳
                 freeboard_m: Optional[float] = None,      # 干舷高度（米）- 若未提供，将基于舰长估算

                 # --- 机动性能核心参数---
                 economic_speed_kn: float = 18.0,          # 经济航速（节）- 节油巡航速度，影响续航效率
                 max_speed_kn: float = 30.0,               # 最大航速（节）- 快速响应与追截能力
                 max_accel_kn_per_min: float = 2.0,        # 最大加速度（节/分钟）- 动力系统响应速度，核心机动指标
                 max_decel_kn_per_min: float = 3.0,        # 最大减速度（节/分钟）- 紧急制动能力
                 max_reverse_speed_kn: float = 8.0,        # 最大倒车航速（节）- 靠泊、避碰、战术倒车能力
                 turning_circle_diameter_m: Optional[float] = None,  # 全速回转直径（米）- 越小越灵活
                # --- 最大自持力 ---
                 fuel_endurance_days: float = 15.0,        # 满载续航天数 - 持续海上作业能力
                 assigned_tasks: List[Dict] = None,        # [{'task_id': 'T1', 'priority': 2, 'duration_days': 3}]

                 weapon_systems: Optional[Dict[str, Any]] = None  # 武器系统配置字典
                 ):
        """
        舰艇类构造函数 - 专用于驱逐外来船只任务场景

        关键改进说明：
        - 不再根据排水量估算几何或航速参数，改为显式输入或提供典型默认值，提升真实性
        - 新增加速度、回转直径、倒车速度、干舷等机动性核心指标
        - 所有参数均可由真实装备数据直接填入，适用于海警船、护卫舰等执法/维权舰艇建模

        参数说明：
        - name: 舰艇名称
        - displacement_tons: 排水量（吨）- 舰艇大小的重要指标，影响威慑效果与适航性
        - draft_m: 吃水深度（米）- 决定可进入浅水区、岛礁潟湖的能力
        - length_m: 舰艇长度（米）- 影响稳定性、干舷高度、甲板空间
        - beam_m: 舰艇宽度（米）- 宽度越大，横稳性越好
        - gm_m: 初稳性高度（米）- 衡量抗倾覆能力，典型值1.0–2.0m
        - freeboard_m: 干舷高度（米）- 船舷高出水面的高度，高干舷利于恶劣海况作业和视觉威慑
        - 机动性能核心参数
        - economic_speed_kn: 经济航速（节）- 日常巡逻常用速度，影响燃油效率
        - max_speed_kn: 最大航速（节）- 紧急追截或快速部署能力
        - max_accel_kn_per_min: 最大加速度（节/分钟）- 从低速到高速的加速能力，反映动力响应
        - max_decel_kn_per_min: 最大减速度（节/分钟）- 紧急减速能力，用于避碰或精确靠帮
        - max_reverse_speed_kn: 最大倒车速度（节）- 倒车机动能力，对近距离执法至关重要
        - turning_circle_diameter_m: 全速回转直径（米）- 舰艇全舵角下稳定回转轨迹直径，越小越灵活

        - assigned_tasks: 分配的任务列表

        - weapon_systems: 武器系统配置字典，包含驱逐任务所需的各种系统
        """
        self.name = name  # 舰艇名称
        self.displacement_tons = displacement_tons  # 排水量（吨）- 舰艇大小指标，影响威慑效果
        self.draft_m = draft_m  # 吃水深度（米）- 影响适航性，决定可进入海域
        self.length_m = length_m  # 舰艇长度（米）- 影响机动性和干舷高度
        self.beam_m = beam_m  # 舰艇宽度（米）- 影响稳定性
        self.gm_m = gm_m  # 初稳性高度（米）- 稳定性指标

        # 干舷高度处理：若未提供，基于舰长估算（典型舰艇总高 ≈ 0.15×长度，干舷 = 总高 - 吃水）
        if freeboard_m is not None:
            self.freeboard_m = freeboard_m
        else:
            estimated_total_height = 0.15 * self.length_m
            self.freeboard_m = max(2.0, estimated_total_height - self.draft_m)  # 干舷不低于2米

        # 机动性能参数（全部显式赋值，不再估算）
        self.economic_speed_kn = economic_speed_kn  # 经济航速（节）- 节油航速
        self.max_speed_kn = max_speed_kn  # 最大航速（节）- 快速响应能力
        self.max_accel_kn_per_min = max_accel_kn_per_min  # 最大加速度（节/分钟）- 核心机动指标
        self.max_decel_kn_per_min = max_decel_kn_per_min  # 最大减速度（节/分钟）
        self.max_reverse_speed_kn = max_reverse_speed_kn  # 最大倒车速度（节）

        # 回转直径处理：若未提供，按经验公式估算（典型为3–5倍舰长）
        if turning_circle_diameter_m is not None:
            self.turning_circle_diameter_m = turning_circle_diameter_m
        else:
            self.turning_circle_diameter_m = 4.0 * self.length_m  # 默认取4倍舰长

        self.fuel_endurance_days = fuel_endurance_days  # 满载续航天数 - 持续作战能力
        self.assigned_tasks = assigned_tasks if assigned_tasks else []  # 分配的任务列表
        self.weapon_systems = weapon_systems if weapon_systems is not None else {}  # 武器系统配置字典

    # 综合机动性评分
    @property
    def agility_score(self) -> float:
        """
        综合机动性评分（0~100分）：专为驱逐外来船只任务设计，衡量舰艇快速响应、灵活机动与恶劣海况适应能力

        评分维度及权重：
            - 加速能力（30%）：最大加速度反映动力系统响应速度，对快速接近目标至关重要
            - 回转性能（25%）：回转直径越小，越能灵活包抄、规避或贴靠目标船
            - 航速能力（20%）：综合最大航速与经济航速，体现高速追截与持续巡逻能力
            - 倒车能力（15%）：最大倒车速度影响紧急制动、靠帮执法、狭窄水域操作
            - 干舷高度（10%）：高干舷提升6级海况下作业稳定性，增强视觉威慑力

        评分逻辑：
            - 各子项按典型优秀值归一化至0~100分
            - 加权求和后限制在0~100范围内
        """
        # 1. 加速能力评分（参考优秀值：3.0 节/分钟）
        accel_score = min(100.0, (self.max_accel_kn_per_min / 3.0) * 100.0)

        # 2. 回转性能评分（参考优秀值：回转直径 ≤ 3倍舰长）
        ideal_turning_diameter = 3.0 * self.length_m
        if self.turning_circle_diameter_m <= ideal_turning_diameter:
            turn_score = 100.0
        else:
            # 超出理想值后线性衰减，衰减至2倍理想值时为0分
            excess_ratio = (self.turning_circle_diameter_m - ideal_turning_diameter) / ideal_turning_diameter
            turn_score = max(0.0, 100.0 - excess_ratio * 100.0)
        turn_score = min(100.0, turn_score)

        # 3. 航速能力评分
        max_speed_score = min(100.0, (self.max_speed_kn / 35.0) * 100.0)      # 35节为高性能参考
        econ_speed_score = min(100.0, (self.economic_speed_kn / 20.0) * 100.0)  # 20节为良好经济航速
        speed_score = 0.6 * max_speed_score + 0.4 * econ_speed_score

        # 4. 倒车能力评分（参考优秀值：8节）
        reverse_score = min(100.0, (self.max_reverse_speed_kn / 8.0) * 100.0)

        # 5. 干舷高度评分（参考优秀值：6米，典型大型海警船干舷）
        freeboard_score = min(100.0, (self.freeboard_m / 6.0) * 100.0)

        # 加权综合计算总机动性评分
        total_agility = (
            0.30 * accel_score +      # 加速能力 30%
            0.25 * turn_score +       # 回转性能 25%
            0.20 * speed_score +      # 航速能力 20%
            0.15 * reverse_score +    # 倒车能力 15%
            0.10 * freeboard_score    # 干舷高度 10%
        )

        return min(100.0, max(0.0, total_agility))  # 严格限制在0~100分

    # 计算非致命威慑
    def compute_deterrence_score(self) -> float:
        """
        计算舰艇在驱赶入侵船只任务中的非致命威慑力评分（0~100分）

        专门用于驱逐外来船只任务，搭载的武器系统主要包括：
        - 水炮系统：核心驱逐武器，用于近距离驱赶
        - 主炮：可鸣炮示警，产生威慑效果
        - 直升机：空中喊话、监视、威慑
        - 强声设备：LRAD声波设备（远距离定向声波设备），可发出强烈声波警告
        - 强光设备：搜索灯，用于夜间驱赶
        - 扩音设备：用于喊话沟通
        - 光电系统：用于监视取证
        - 快艇：用于近距离接触驱赶

        适用于：海上维权、护渔、驱离不明船只等非战争军事行动

        评分维度：
            - 水炮系统（核心）- 驱逐外来船只的主要武器
            - 主炮威慑（可鸣炮示警）- 产生威慑效果
            - 航空能力（直升机喊话/巡逻）- 空中威慑
            - 电子威慑（强光、声波）- 非致命威慑手段
        """

        ws = self.weapon_systems
        score = 0.0

        # 1. 水炮系统（驱逐外来船只的核心武器，射程远、威力大）
        has_water_cannon = ws.get('water_cannon', False)
        water_cannon_range = ws.get('water_cannon_range_m', 0)  # 射程（米）
        if has_water_cannon:
            # 射程 > 100m 为有效，>150m 为优秀
            wc_score = min(100.0, (water_cannon_range / 150.0) * 100.0)
            score += 0.35 * wc_score  # 权重35%，最重要
        else:
            score += 0.0  # 无水炮大幅扣分

        # 2. 主炮威慑（口径+数量，可鸣炮示警）
        gun_caliber = ws.get('main_gun_caliber_mm', 0)
        gun_count = ws.get('main_gun_count', 0)
        if gun_caliber >= 76 and gun_count >= 1:
            # 76mm 及以上可有效威慑，127mm 更佳
            gun_score = min(100.0, (gun_caliber / 130.0) * 100.0)  # 130mm 为参考
            score += 0.25 * gun_score  # 权重25%
        # 否则此项为0

        # 3. 航空能力（直升机用于喊话、监视、空中威慑）
        helos = ws.get('helicopters', 0)
        if helos >= 1:
            # 有直升机即可执行空中威慑
            score += 0.20 * 100.0  # 权重20%
        # 否则0

        # 4. 电子威慑（强光、LRAD 声波（远距离定向声波设备）、激光炫目等非致命武器）
        has_lrad = ws.get('has_lrad', False)  # LRAD强声设备
        has_searchlight = ws.get('has_searchlight', False)  # 强光搜索灯
        loudspeaker_power = ws.get('loudspeaker_power_w', 0)  # 扩音器功率
        ew_score = 0.0
        if has_lrad:
            ew_score += 60  # LRAD 是驱赶利器
        if has_searchlight:
            ew_score += 40  # 强光可用于夜间威慑
        if loudspeaker_power >= 500:  # 大功率扩音器
            ew_score += 30
        elif loudspeaker_power >= 100:
            ew_score += 15
        score += 0.15 * min(100.0, ew_score)  # 权重15%

        return min(100.0, score)




"""
舰艇驱逐任务推荐系统 - 使用实例
场景：某外籍船只在南海岛礁附近可疑徘徊，需调派我方海警船执行驱离任务
"""

if __name__ == "__main__":

    # ================================
    # 构建我方候选舰艇编队
    # ================================
    my_vessels = [
        # 大型万吨海警船 - 高威慑、高续航
        Vessel(
            name="Haijing_5901",
            displacement_tons=12000,
            draft_m=6.5,
            length_m=165.0,
            beam_m=20.0,
            freeboard_m=7.0,
            economic_speed_kn=18.0,
            max_speed_kn=25.0,
            max_accel_kn_per_min=1.8,
            max_reverse_speed_kn=7.0,
            turning_circle_diameter_m=600.0,
            fuel_endurance_days=60.0,
            weapon_systems={
                'water_cannon': True,
                'water_cannon_range_m': 150,
                'main_gun_caliber_mm': 76,
                'main_gun_count': 1,
                'helicopters': 1,
                'has_lrad': True,
                'has_searchlight': True,
                'loudspeaker_power_w': 800,
                'has_eo_ir_system': True,
                'eo_range_km': 12.0,
                'rigid_hull_inflatable_boats': 4
            }
        ),
        # 中型海警船 - 机动灵活
        Vessel(
            name="Haijing_3306",
            displacement_tons=3500,
            draft_m=4.2,
            length_m=100.0,
            beam_m=13.0,
            freeboard_m=4.8,
            economic_speed_kn=20.0,
            max_speed_kn=32.0,
            max_accel_kn_per_min=2.8,
            max_reverse_speed_kn=9.0,
            turning_circle_diameter_m=350.0,
            fuel_endurance_days=20.0,
            weapon_systems={
                'water_cannon': True,
                'water_cannon_range_m': 100,
                'main_gun_caliber_mm': 30,
                'main_gun_count': 1,
                'helicopters': 0,
                'has_lrad': True,
                'has_searchlight': True,
                'loudspeaker_power_w': 500,
                'has_eo_ir_system': True,
                'eo_range_km': 6.0,
                'rigid_hull_inflatable_boats': 2
            }
        ),
        # 高速执法艇 - 极强机动性
        Vessel(
            name="Haijing_RHIB_01",
            displacement_tons=80,
            draft_m=1.2,
            length_m=15.0,
            beam_m=4.0,
            freeboard_m=1.8,
            economic_speed_kn=25.0,
            max_speed_kn=45.0,
            max_accel_kn_per_min=5.0,
            max_reverse_speed_kn=12.0,
            turning_circle_diameter_m=40.0,
            fuel_endurance_days=3.0,
            weapon_systems={
                'water_cannon': True,
                'water_cannon_range_m': 60,
                'main_gun_caliber_mm': 12.7,
                'main_gun_count': 1,
                'helicopters': 0,
                'has_lrad': False,
                'has_searchlight': True,
                'loudspeaker_power_w': 200,
                'has_eo_ir_system': False,
                'rigid_hull_inflatable_boats': 0
            }
        )]
