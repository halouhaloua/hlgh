from shapely.geometry import mapping
from fastapi import APIRouter
from function.schema import  IslandPatrolRequest, ApiResponse
from function.patrol.patrol_planner import create_full_voyage_path


router = APIRouter()
#------------------------------- 获取巡航线路api ----------------------------
# 辅助函数：将 Shapely 几何对象转为 GeoJSON 兼容格式
def geometry_to_geojson(geom):
    if geom is None:
        return None
    try:
        return mapping(geom)
    except Exception as e:
        print(e)
        return str(geom)  # fallback


@router.post("/island_patrol")
def island_patrol_api(request: IslandPatrolRequest):
    """
    生成岛屿巡逻路径：
    - 若仅提供 ring1_points：返回单岛巡逻环
    - 若同时提供 ring1_points 和 ring2_points：返回双岛8字形联合巡逻路径
    """
    try:
        result = create_full_voyage_path(
            patrol_offset_nm=request.patrol_offset_nm,
            speed=request.speed_knots,
            ring1_points=[(pt[0], pt[1]) for pt in request.ring1_points],  # 转为 (lon, lat) tuple
            ring2_points=[(pt[0], pt[1]) for pt in request.ring2_points] if request.ring2_points else None,
            name_1=request.name_1,
            name_2=request.name_2,
            start = request.start,
            waypoints = request.waypoints,
            point_obstacles = request.point_obstacles,
            polygon_obstacles = request.polygon_obstacles,
            tons = request.tons,
        )

        # 从 result 中获取 voyage_path 部分
        voyage_result = result["voyage_path"]

        # 序列化结果：将 Shapely 对象转为 GeoJSON 或坐标列表
        serializable_result = {
            "ring1(diaoyu)": {
                "name": voyage_result["diaoyu"]["name"],
                "ring_coords": voyage_result["diaoyu"]["ring_coords"],
                "total_distance_nm": voyage_result["diaoyu"]["total_distance_nm"],
                "cycle_time_hours": voyage_result["diaoyu"]["cycle_time_hours"],
                "polygon": geometry_to_geojson(voyage_result["diaoyu"]["polygon"]),
                "geometry": geometry_to_geojson(voyage_result["diaoyu"]["geometry"])
            }
        }

        if "chiwei" in voyage_result:
            serializable_result.update({
                "ring2(chiwei)": {
                    "name": voyage_result["chiwei"]["name"],
                    "ring_coords": voyage_result["chiwei"]["ring_coords"],
                    "total_distance_nm": voyage_result["chiwei"]["total_distance_nm"],
                    "cycle_time_hours": voyage_result["chiwei"]["cycle_time_hours"],
                    "polygon": geometry_to_geojson(voyage_result["chiwei"]["polygon"]),
                    "geometry": geometry_to_geojson(voyage_result["chiwei"]["geometry"])
                },
                "connection": voyage_result["connection"],
                "union_geometry": geometry_to_geojson(voyage_result["union_geometry"]),
                "eight_shape_path": voyage_result["eight_shape_path"]
            })

        # 添加其他路径信息
        serializable_result.update({
            "path_to_patrol": result["path_to_patrol"],
            "closest_detail": result["closest_detail"],
            "full_union_path": result["full_union_path"]
        })

        return ApiResponse(
            code=200,
            data=serializable_result,
            msg="巡航路线规划成功"
        )

    except ValueError as e:
        return ApiResponse(
            code=400,
            data=None,
            msg=f"巡航路线规划失败: {str(e)}"
        )
    except Exception as e:
        return ApiResponse(
            code=500,
            data=None,
            msg=f"巡航路线规划失败: {str(e)}"
        )
