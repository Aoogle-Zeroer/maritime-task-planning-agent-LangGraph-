import math
import litellm
from config import Config
from utils.json_parser import extract_json_from_text
from graph.state import AgentState

# COLREGs 规则注入（调研报告核心任务）
COLREGS_PROMPT = """
你是一名专业的海上船舶任务规划智能体，必须严格遵守《国际海上避碰规则》(COLREGs)。

【核心 COLREGs 规则】（必须遵循）：

1. 规则第 13 条 - 追越局面：
   - 任何船舶在追越任何他船时，应给被追越船让路
   - 直到最后驶过让清为止

2. 规则第 14 条 - 对遇局面：
   - 两船在相反或接近相反的航向上相遇
   - 各应向右转向，从而从他船的左舷驶过

3. 规则第 15 条 - 交叉相遇局面：
   - 当两船交叉相遇致有构成碰撞危险时
   - 有他船在本船右舷的船舶应给他船让路
   - 如当时环境许可，还应避免横越他船的前方

4. 规则第 16 条 - 让路船行动：
   - 须及早地采取大幅度的行动，宽裕地让清他船

5. 规则第 8 条 - 避免碰撞的行动：
   - 行动应及早地进行，并应充分注意运用良好的船艺
   - 行动幅度应足够大，使他船通过视觉或雷达观测时容易察觉到

【输出要求】：
1. 必须输出 JSON 格式：{"waypoints": [...], "explanation": "详细说明"}
2. explanation 中必须包含：
   - 检测到的会遇局面类型（对遇/交叉/追越）
   - 引用的 COLREGs 规则条款
   - 采取的具体避让行动及理由
3. 示例解释格式：
   "检测到右舷交叉来船，根据 COLREGs 规则第 15 条，本船为让路船，
   应向右转向避让。已规划 5 个航点，确保安全距离。"
"""

SYSTEM_PROMPT = """You are a maritime vessel path planning assistant.

Task: Plan a safe waypoint sequence from start to end, avoiding all obstacles and vessels.

""" + COLREGS_PROMPT + """

Safety Rules (CRITICAL):
1. NO point on the path can enter obstacle circular areas
2. Distance from ANY point on path to obstacle center MUST be >= obstacle radius
3. When encountering other vessels, follow COLREGs rules
4. Use curved or zigzag paths, avoid straight lines through obstacles

Output Requirements (STRICT):
1. Output ONLY valid JSON, no other text
2. Format: {"waypoints": [{"x": number, "y": number}, ...], "explanation": "string"}
3. Include start and end points in waypoints
4. Generate at least 5 waypoints for better safety
5. explanation MUST include COLREGs rule reference and encounter situation

Example:
{
  "waypoints": [{"x": -50, "y": -50}, {"x": -50, "y": 0}, {"x": -30, "y": 30}, {"x": 30, "y": 30}, {"x": 50, "y": 50}],
  "explanation": "检测到右舷交叉来船，根据 COLREGs 规则第 15 条，本船为让路船，应向右转向避让。已规划 5 个航点，确保安全距离。"
}
"""


def _analyze_obstacles(obstacles):
    """分析障碍物分布情况"""
    if len(obstacles) < 2:
        return "Single obstacle, direct detour"
    analysis = []
    for i in range(len(obstacles)):
        for j in range(i + 1, len(obstacles)):
            if len(obstacles[i]) >= 3 and len(obstacles[j]) >= 3:
                dist = math.sqrt(
                    (obstacles[i][0] - obstacles[j][0]) ** 2 +
                    (obstacles[i][1] - obstacles[j][1]) ** 2
                )
                min_gap = dist - obstacles[i][2] - obstacles[j][2]
                if min_gap < 0:
                    analysis.append(f"- Obstacle{i + 1} and {j + 1}: OVERLAPPED (gap {min_gap:.1f}m) - MUST GO AROUND")
                elif min_gap < 15:
                    analysis.append(
                        f"- Obstacle{i + 1} and {j + 1}: TOO NARROW (gap {min_gap:.1f}m) - DO NOT PASS BETWEEN")
                elif min_gap < 30:
                    analysis.append(f"- Obstacle{i + 1} and {j + 1}: NARROW (gap {min_gap:.1f}m) - PASS WITH CAUTION")
                else:
                    analysis.append(f"- Obstacle{i + 1} and {j + 1}: WIDE (gap {min_gap:.1f}m) - SAFE TO PASS")
    return "\n".join(analysis) if analysis else "Obstacles well separated"


def _detect_encounter_situation(start_pos, end_pos, vessels):
    """检测会遇局面（COLREGs 核心功能）"""
    if not vessels:
        return "无动态来船，仅需避让静态障碍物"

    situations = []

    own_heading = math.degrees(math.atan2(end_pos[1] - start_pos[1], end_pos[0] - start_pos[0]))
    if own_heading < 0:
        own_heading += 360

    for i, vessel in enumerate(vessels):
        rel_x = vessel['x'] - start_pos[0]
        rel_y = vessel['y'] - start_pos[1]
        distance = math.sqrt(rel_x ** 2 + rel_y ** 2)

        rel_bearing = math.degrees(math.atan2(rel_y, rel_x)) - own_heading
        if rel_bearing < 0:
            rel_bearing += 360
        if rel_bearing > 180:
            rel_bearing -= 360

        vessel_heading = vessel.get('heading', 0)
        heading_diff = abs(vessel_heading - own_heading)
        if heading_diff > 180:
            heading_diff = 360 - heading_diff

        vessel_radius = vessel.get('radius', 5.0)

        if heading_diff > 150 and abs(rel_bearing) < 30:
            situation = "对遇局面 (COLREGs Rule 14)"
            action = "双方应各自向右转向，从他船左舷驶过"
        elif 5 < rel_bearing < 112.5:
            situation = "右舷交叉相遇 (COLREGs Rule 15)"
            action = "本船为让路船，应向右转向避让，避免横越他船前方"
        elif -112.5 < rel_bearing < -5:
            situation = "左舷交叉相遇 (COLREGs Rule 15)"
            action = "本船为直航船，保持航向航速，密切观察来船行动"
        elif heading_diff < 30:
            if vessel.get('speed', 0) < 5:
                situation = "追越局面 (COLREGs Rule 13)"
                action = "本船为追越船，应给被追越船让路，直到驶过让清"
            else:
                situation = "同向航行 (COLREGs Rule 13)"
                action = "保持安全距离，注意相对速度"
        else:
            situation = "一般会遇"
            action = "保持警惕，必要时采取避让行动"

        situations.append(
            f"来船{i + 1}: 方位{rel_bearing:.0f}度，距离{distance:.0f}m, 速度{vessel.get('speed', 0):.1f}m/s, 半径{vessel_radius}m, {situation} - {action}")

    return "; ".join(situations)


def _point_to_segment_distance(px, py, x1, y1, x2, y2):
    """计算点到线段的最短距离"""
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 and dy == 0:
        return math.sqrt((px - x1) ** 2 + (py - y1) ** 2)
    t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
    proj_x, proj_y = x1 + t * dx, y1 + t * dy
    return math.sqrt((px - proj_x) ** 2 + (py - proj_y) ** 2)


def _validate_path_with_segments(waypoints, obstacles, safety_margin=0.0):
    """验证路径：检查所有航点和航点之间的线段（密集采样）"""
    # 1. 验证所有航点
    for i, wp in enumerate(waypoints):
        for obs in obstacles:
            if len(obs) >= 3:
                obs_x, obs_y, radius = obs[0], obs[1], obs[2]
                dist_to_center = math.sqrt((wp['x'] - obs_x) ** 2 + (wp['y'] - obs_y) ** 2)
                min_allowed = radius + safety_margin

                if dist_to_center < min_allowed:
                    return False, f"Waypoint{i} ({wp['x']:.1f}, {wp['y']:.1f}) TOO CLOSE to Obstacle! Distance {dist_to_center:.1f}m < required {min_allowed:.1f}m"

    # 2. 验证航点之间的线段（密集采样检查）
    for i in range(len(waypoints) - 1):
        wp1, wp2 = waypoints[i], waypoints[i + 1]

        segment_length = math.sqrt((wp2['x'] - wp1['x']) ** 2 + (wp2['y'] - wp1['y']) ** 2)
        num_samples = max(10, int(segment_length / 2))

        for s in range(num_samples + 1):
            t = s / num_samples
            sample_x = wp1['x'] + t * (wp2['x'] - wp1['x'])
            sample_y = wp1['y'] + t * (wp2['y'] - wp1['y'])

            for obs in obstacles:
                if len(obs) >= 3:
                    obs_x, obs_y, radius = obs[0], obs[1], obs[2]
                    dist_to_center = math.sqrt((sample_x - obs_x) ** 2 + (sample_y - obs_y) ** 2)
                    min_allowed = radius + safety_margin

                    if dist_to_center < min_allowed:
                        return False, f"Segment{i}-{i + 1} at {t * 100:.0f}% intersects Obstacle! Distance {dist_to_center:.1f}m < required {min_allowed:.1f}m"

    return True, ""


def _generate_fallback_path(start_pos, end_pos, obstacles):
    """改进的备用路径生成：使用多航点绕行策略"""
    print("[Planner] Generating improved fallback path...")

    start_x, start_y = start_pos
    end_x, end_y = end_pos

    waypoints = [{"x": start_x, "y": start_y}]

    dx = end_x - start_x
    dy = end_y - start_y

    obs_centers = []
    max_radius = 0
    for obs in obstacles:
        if len(obs) >= 3:
            obs_centers.append((obs[0], obs[1], obs[2]))
            max_radius = max(max_radius, obs[2])

    if obs_centers:
        mid_x = (start_x + end_x) / 2
        mid_y = (start_y + end_y) / 2

        mid_safe = True
        for obs_x, obs_y, radius in obs_centers:
            dist = math.sqrt((mid_x - obs_x) ** 2 + (mid_y - obs_y) ** 2)
            if dist < radius + 20:
                mid_safe = False
                break

        if not mid_safe:
            if abs(dx) > abs(dy):
                offset_x = 0
                offset_y = max_radius + 40 if dy >= 0 else -(max_radius + 40)
            else:
                offset_x = max_radius + 40 if dx >= 0 else -(max_radius + 40)
                offset_y = 0

            waypoints.append({"x": start_x + offset_x * 0.3, "y": start_y + offset_y * 0.3})
            waypoints.append({"x": start_x + offset_x * 0.5, "y": start_y + offset_y * 0.5})
            waypoints.append({"x": mid_x + offset_x, "y": mid_y + offset_y})
            waypoints.append({"x": end_x + offset_x * 0.5, "y": end_y + offset_y * 0.5})
            waypoints.append({"x": end_x + offset_x * 0.3, "y": end_y + offset_y * 0.3})
        else:
            waypoints.append({"x": mid_x, "y": mid_y})
    else:
        waypoints.append({"x": end_x, "y": end_y})

    if waypoints[-1]['x'] != end_x or waypoints[-1]['y'] != end_y:
        waypoints.append({"x": end_x, "y": end_y})

    is_valid, error = _validate_path_with_segments(waypoints, obstacles, safety_margin=5.0)
    if not is_valid:
        print(f"[Planner] Fallback path validation failed: {error}")
        print("[Planner] Applying additional offset...")
        for wp in waypoints[1:-1]:
            wp['y'] += 30

    print(f"[Planner] Fallback path generated: {len(waypoints)} waypoints")
    return waypoints, "备用路径：多点绕行策略，遵循 COLREGs 规则第 8 条（及早采取大幅度行动）"


def planner_node(state):
    """规划节点：调用 LLM 生成路径（含 COLREGs 规则）"""
    print(f"\n{'=' * 60}")
    print(f"[Planner] Attempt {state['retry_count'] + 1}/{state['max_retries']}")
    print(f"{'=' * 60}")

    obstacles_desc = [f"Obstacle{i + 1}: center ({o[0]}, {o[1]}), radius {o[2]}m" for i, o in
                      enumerate(state['obstacles'])]
    obstacle_analysis = _analyze_obstacles(state['obstacles'])

    # 检测来船会遇局面
    vessels = state.get('vessels', [])
    encounter_situation = _detect_encounter_situation(state['start_pos'], state['end_pos'], vessels)

    user_content = f"""Task:
- Start: {state['start_pos']}
- End: {state['end_pos']}
- Safety: Path CANNOT enter obstacle circles (distance to center >= radius)

Obstacles:
{chr(10).join(obstacles_desc)}

Analysis:
{obstacle_analysis}

Encounter Situation:
{encounter_situation}

IMPORTANT: 
1. If obstacles are close together, go AROUND them, not between them!
2. Follow COLREGs rules for vessel encounters
3. In explanation, cite specific COLREGs rule numbers (Rule 8, 13, 14, 15, 16)
4. Use professional maritime terminology in Chinese
"""

    if state['validation_error']:
        user_content += f"\nPrevious error: {state['validation_error']}\nFix this and output valid JSON!"

    user_content += "\n\nOutput ONLY JSON: {\"waypoints\": [{\"x\": num, \"y\": num}, ...], \"explanation\": \"text with COLREGs reference in Chinese\"}"

    messages = state['messages'] + [{"role": "user", "content": user_content}]

    try:
        print(f"[Planner] Model: {Config.LLM_MODEL}")
        print(f"[Planner] API Base: {Config.LLM_BASE_URL}")

        response = litellm.completion(
            model=Config.LLM_MODEL,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}] + messages,
            api_key=Config.LLM_API_KEY,
            api_base=Config.LLM_BASE_URL,
            temperature=0.1,
            timeout=30
        )

        if not response or not response.choices or len(response.choices) == 0:
            print("[Planner] ERROR: Empty API response")
            raise Exception("Empty API response")

        content = response.choices[0].message.content

        if not content or len(content.strip()) == 0:
            print("[Planner] ERROR: Empty content")
            raise Exception("Empty content")

        print(f"[Planner] LLM Output:\n{content[:500]}...")

        plan_data = extract_json_from_text(content)
        print(f"[Planner] Parsed: {plan_data}")

        if not plan_data or 'waypoints' not in plan_data or len(plan_data.get('waypoints', [])) == 0:
            print("[Planner] ERROR: No waypoints")

            if state['retry_count'] + 1 >= state['max_retries']:
                waypoints, explanation = _generate_fallback_path(
                    state['start_pos'], state['end_pos'], state['obstacles']
                )
                return {
                    "waypoints": waypoints,
                    "explanation": explanation,
                    "messages": messages + [{"role": "assistant", "content": content}],
                    "validation_error": "",
                    "retry_count": state['retry_count'] + 1
                }

            return {
                "messages": messages + [{"role": "assistant", "content": content}],
                "validation_error": "No valid waypoints",
                "retry_count": state['retry_count'] + 1
            }

        is_valid, error = _validate_path_with_segments(plan_data['waypoints'], state['obstacles'], safety_margin=0.0)
        if not is_valid:
            print(f"[Planner] LLM path validation failed: {error}")

            if state['retry_count'] + 1 >= state['max_retries']:
                print("[Planner] Using fallback path instead")
                waypoints, explanation = _generate_fallback_path(
                    state['start_pos'], state['end_pos'], state['obstacles']
                )
                return {
                    "waypoints": waypoints,
                    "explanation": explanation + " (fallback)",
                    "messages": messages + [{"role": "assistant", "content": content}],
                    "validation_error": "",
                    "retry_count": state['retry_count'] + 1
                }

            return {
                "messages": messages + [{"role": "assistant", "content": content}],
                "validation_error": error,
                "retry_count": state['retry_count'] + 1
            }

        print(f"[Planner] SUCCESS: {len(plan_data['waypoints'])} waypoints, validated")
        return {
            "waypoints": plan_data['waypoints'],
            "explanation": plan_data.get('explanation', ''),
            "messages": messages + [{"role": "assistant", "content": content}],
            "validation_error": "",
            "retry_count": state['retry_count'] + 1
        }

    except Exception as e:
        print(f"[Planner] EXCEPTION: {str(e)}")

        if state['retry_count'] + 1 >= state['max_retries']:
            waypoints, explanation = _generate_fallback_path(
                state['start_pos'], state['end_pos'], state['obstacles']
            )
            return {
                "waypoints": waypoints,
                "explanation": explanation + " (fallback)",
                "messages": messages,
                "validation_error": "",
                "retry_count": state['retry_count'] + 1
            }

        return {
            "messages": messages,
            "validation_error": f"API Error: {str(e)}",
            "retry_count": state['retry_count'] + 1
        }


def validator_node(state):
    """验证节点：几何安全性检查"""
    print("[Validator] Validating path with dense sampling...")
    if not state['waypoints']:
        return {"validation_status": "FAILED", "validation_error": "No waypoints"}

    is_valid, error_msg = _validate_path_with_segments(state['waypoints'], state['obstacles'], safety_margin=0.0)

    if is_valid:
        print("[Validator] PASSED")
        return {
            "validation_status": "SAFE",
            "validation_error": "",
            "explanation": state['explanation'] + " [VALIDATED]"
        }
    else:
        print(f"[Validator] FAILED: {error_msg}")
        return {
            "validation_status": "RISKY",
            "validation_error": error_msg
        }


def route_after_validation(state):
    """路由节点：决定下一步走向"""
    if state['validation_status'] == 'SAFE':
        return "end"
    if state['retry_count'] >= state['max_retries']:
        return "end"
    return "retry"
