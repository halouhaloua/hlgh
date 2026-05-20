from pathlib import Path

# 获取geojson文件的路径
script_dir = Path(__file__).parent.parent.resolve()

# 海图数据
GEOJSON_PATH = script_dir / "gis_data" / "C1100103.geojson"
# 风浪高数据
WAVES_HEIGHT_PATH = script_dir / "gis_data" / "有效波高"
# 网格数据
GRID_SAVE_PATH = script_dir / "output" / "grid.json"

# 网格参数
GRID_CELL_LENGTH: float = 0.05 # 网格的分辨力，单位：度°

# 列表属性索引
idx = {
    "cost": 0,
    "wind_wave_height": 1,
    "lon": 2,
    "lat": 3,
}

# 不同吨位船只抗风浪等级
TONS = {
    '3': [0, 1000],
    '4': [1000, 3000],
    '5': [3000, 99999999],
}

# 基线
BASE_LINE = {
    'diaoyu_points': [
        (123.4583, 25.7350), (123.4567, 25.7367), (123.4567, 25.7400),
        (123.4583, 25.7450), (123.6783, 25.9300), (123.6850, 25.9300),
        (123.6883, 25.9267), (123.6900, 25.9233), (123.6900, 25.9217),
        (123.5567, 25.7200), (123.5533, 25.7200), (123.4600, 25.7333),
        (123.4583, 25.7350)
    ],
    'chiwei_points': [
        (124.5617, 25.9217), (124.5533, 25.9200), (124.5550, 25.9217),
        (124.5583, 25.9250), (124.5617, 25.9250), (124.5617, 25.9217)
    ]
}

# 数据库配置
class DatabaseConfig:
    USERNAME = 'root'
    PASSWORD = '123456'
    HOST = 'localhost'
    PORT = 3306
    DATABASE = 'hlgh'
    TABLE = 'hlgh_ship_unit'

    # 使用 sqlalchemy
    @classmethod
    def get_sqlalchemy_uri(cls) -> str:
        return f"mysql+pymysql://{cls.USERNAME}:{cls.PASSWORD}@{cls.HOST}:{cls.PORT}/{cls.DATABASE}?charset=utf8mb4"

    # 使用 PyMySQL
    @classmethod
    def get_pymysql_conn_dict(cls) -> dict:
        return {
            'host': cls.HOST,
            'port': cls.PORT,
            'user': cls.USERNAME,
            'password': cls.PASSWORD,
            'database': cls.DATABASE,
            'charset': 'utf8mb4'
        }

