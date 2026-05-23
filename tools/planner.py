"""tp_route_optimize — geohash 聚类 + TSP 路线优化（确定性算法）"""
import math
import logging

try:
    import geohash
except ImportError:
    geohash = None

try:
    from ortools.constraint_solver import routing_enums_pb2, pywrapcp
    HAS_ORTOOLS = True
except ImportError:
    HAS_ORTOOLS = False

logger = logging.getLogger("tools.planner")


def geo_cluster(pois: list[dict], precision: int = 5) -> list[list[dict]]:
    """基于 geohash 将 POI 按地理位置分组"""
    if not pois or len(pois) <= 3 or geohash is None:
        return [pois] if pois else []

    groups = {}
    for poi in pois:
        lat = poi.get("lat")
        lng = poi.get("lng")
        if lat is None or lng is None:
            groups.setdefault("unknown", []).append(poi)
            continue
        try:
            gh = geohash.encode(lat, lng, precision=precision)
            groups.setdefault(gh, []).append(poi)
        except Exception:
            groups.setdefault("unknown", []).append(poi)

    result = list(groups.values())
    result.sort(key=lambda g: g[0].get("name", ""))
    return result


def _haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """计算两点间球面距离（米）"""
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (math.sin(dphi / 2) ** 2 +
         math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _solve_tsp_ortools(dist: list[list[float]], timeout_ms: int) -> list[int] | None:
    """OR-Tools TSP 求解"""
    n = len(dist)
    manager = pywrapcp.RoutingIndexManager(n, 1, 0)
    routing = pywrapcp.RoutingModel(manager)

    def distance_callback(from_index, to_index):
        return int(dist[manager.IndexToNode(from_index)][manager.IndexToNode(to_index)])

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.time_limit.seconds = max(1, timeout_ms // 1000)
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )

    solution = routing.SolveWithParameters(search_parameters)
    if solution:
        index = routing.Start(0)
        order = []
        while not routing.IsEnd(index):
            order.append(manager.IndexToNode(index))
            index = solution.Value(routing.NextVar(index))
        return order
    return None


def _greedy_nearest_neighbor(dist: list[list[float]]) -> list[int]:
    """贪心最近邻降级算法"""
    n = len(dist)
    visited = [False] * n
    order = [0]
    visited[0] = True
    for _ in range(1, n):
        last = order[-1]
        nearest = min(
            (j for j in range(n) if not visited[j]),
            key=lambda j: dist[last][j],
        )
        order.append(nearest)
        visited[nearest] = True
    return order


def route_optimize(
    poi_list: list[dict],
    max_poi_per_day: int = 8,
    timeout_ms: int = 5000,
) -> dict:
    """tp_route_optimize 工具入口

    Args:
        poi_list: [{"name":..., "lat":..., "lng":..., ...}, ...]
        max_poi_per_day: 单日最大 POI 数，默认 8
        timeout_ms: TSP 求解超时

    Returns:
        {"optimized_routes": [[indices_day1], ...], "total_pois": N,
         "days": D, "reasoning": "...", "source": "ortools_tsp + geohash"}
    """
    if not poi_list:
        return {
            "optimized_routes": [],
            "total_pois": 0,
            "days": 0,
            "reasoning": "无 POI 数据，跳过路线优化",
            "source": "",
        }

    # Step 1: geohash 聚类
    clusters = geo_cluster(poi_list, precision=5)
    flat_pois = [p for cluster in clusters for p in cluster]

    # Step 2: 检查坐标可用性
    has_coords = all(
        p.get("lat") is not None and p.get("lng") is not None
        for p in flat_pois
    )

    ordered_indices = []
    if has_coords and len(flat_pois) > 2:
        n = len(flat_pois)
        dist = [[0.0] * n for _ in range(n)]
        for i in range(n):
            for j in range(i + 1, n):
                d = _haversine(
                    flat_pois[i].get("lat", 0), flat_pois[i].get("lng", 0),
                    flat_pois[j].get("lat", 0), flat_pois[j].get("lng", 0),
                )
                dist[i][j] = dist[j][i] = d

        if HAS_ORTOOLS:
            try:
                order = _solve_tsp_ortools(dist, timeout_ms)
            except Exception:
                order = None
        else:
            order = None

        if order is None:
            order = _greedy_nearest_neighbor(dist)

        ordered_indices = order
    else:
        ordered_indices = list(range(len(flat_pois)))

    # Step 3: 按天分组（单日 ≤ max_poi_per_day）
    n_pois = len(ordered_indices)
    n_days = max(1, (n_pois + max_poi_per_day - 1) // max_poi_per_day)
    routes = []
    for d in range(n_days):
        start = d * max_poi_per_day
        end = min(start + max_poi_per_day, n_pois)
        routes.append(ordered_indices[start:end])

    return {
        "optimized_routes": routes,
        "total_pois": n_pois,
        "days": n_days,
        "reasoning": (
            f"按geohash就近聚类（precision=5），"
            f"TSP求解最短路径，单日POI≤{max_poi_per_day}，"
            f"共{n_days}天行程"
        ),
        "source": f"ortools_tsp + geohash（{'OR-Tools' if HAS_ORTOOLS else '贪心降级'}）",
    }
