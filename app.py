import streamlit as st
import plotly.graph_objects as go
import math
import time
from config import Config
from simulator.vessel_mock import VesselMock
from graph.workflow import build_planning_graph
from graph.state import AgentState

st.set_page_config(page_title="海上作业任务规划智能体", layout="wide")
st.title("海上作业任务规划智能体 (COLREGs)")

# 减少闪烁的 CSS
st.markdown("""
<style>
    div[data-testid="stVerticalBlock"] {gap: 0.5rem;}
    .stAlert {margin: 0.5rem 0;}
    section.main > div {padding-top: 2rem;}
</style>
""", unsafe_allow_html=True)

# 初始化 Session State
if 'vessel' not in st.session_state:
    st.session_state.vessel = VesselMock(x=-50, y=-50, speed=1.0, radius=5.0)
if 'plan_result' not in st.session_state:
    st.session_state.plan_result = None
if 'graph_app' not in st.session_state:
    st.session_state.graph_app = build_planning_graph()
if 'dynamic_vessels_init' not in st.session_state:
    st.session_state.dynamic_vessels_init = []
if 'anim_frame' not in st.session_state:
    st.session_state.anim_frame = 0
if 'anim_total' not in st.session_state:
    st.session_state.anim_total = 0
if 'anim_running' not in st.session_state:
    st.session_state.anim_running = False
if 'anim_data' not in st.session_state:
    st.session_state.anim_data = None

with st.sidebar:
    st.header("场景设置")

    col1, col2 = st.columns(2)
    with col1:
        start_x = st.number_input("起点 X", value=-50.0, key="start_x", disabled=st.session_state.anim_running)
        start_y = st.number_input("起点 Y", value=-50.0, key="start_y", disabled=st.session_state.anim_running)
    with col2:
        end_x = st.number_input("终点 X", value=50.0, key="end_x", disabled=st.session_state.anim_running)
        end_y = st.number_input("终点 Y", value=50.0, key="end_y", disabled=st.session_state.anim_running)

    st.subheader("本船设置")
    own_speed = st.slider("本船速度 (m/s)", min_value=0.5, max_value=5.0, value=1.0, step=0.5, key="own_speed",
                          disabled=st.session_state.anim_running)
    own_radius = st.number_input("本船半径 (m)", value=5.0, min_value=1.0, max_value=20.0, key="own_radius",
                                 disabled=st.session_state.anim_running)
    st.session_state.vessel.speed = own_speed
    st.session_state.vessel.radius = own_radius

    st.subheader("圆形障碍物设置")
    obs_input = st.text_area("障碍物坐标 (x, y, radius)", "0, 0, 15\n20, 20, 10", key="obs_input", height=100,
                             disabled=st.session_state.anim_running)

    obstacles = []
    for line in obs_input.strip().split('\n'):
        try:
            parts = [p.strip() for p in line.split(',')]
            if len(parts) >= 3:
                obstacles.append([float(parts[0]), float(parts[1]), float(parts[2])])
        except:
            pass

    st.subheader("动态来船设置")
    vessel_input = st.text_area("来船信息 (x, y, 航向，速度，半径)", "30, 10, 270, 0.8, 6", key="vessel_input", height=80,
                                disabled=st.session_state.anim_running)

    vessels = []
    for line in vessel_input.strip().split('\n'):
        try:
            parts = [p.strip() for p in line.split(',')]
            if len(parts) >= 5:
                vessels.append({
                    'x': float(parts[0]), 'y': float(parts[1]),
                    'heading': float(parts[2]), 'speed': float(parts[3]), 'radius': float(parts[4])
                })
        except:
            pass

    user_cmd = st.text_input("指令", "请规划一条安全路径到达终点，遵循 COLREGs 规则。", key="user_cmd",
                             disabled=st.session_state.anim_running)

    if st.button("重新规划", key="btn_replan"):
        st.session_state.plan_result = None
        st.session_state.anim_running = False
        st.session_state.anim_frame = 0
        st.session_state.anim_data = None
        st.session_state.dynamic_vessels_init = []
        st.rerun()

    if st.button("生成规划", key="btn_plan"):
        if not Config.validate():
            st.error("API 配置不完整")
            st.stop()

        with st.spinner("规划中..."):
            st.session_state.dynamic_vessels_init = [
                {'x': v['x'], 'y': v['y'], 'heading': v['heading'], 'speed': v['speed'], 'radius': v['radius']}
                for v in vessels
            ]

            initial_state = {
                "start_pos": [start_x, start_y],
                "end_pos": [end_x, end_y],
                "obstacles": obstacles,
                "vessels": st.session_state.dynamic_vessels_init,
                "user_instruction": user_cmd,
                "own_speed": own_speed,
                "waypoints": [],
                "explanation": "",
                "validation_status": "PENDING",
                "messages": [],
                "validation_error": "",
                "retry_count": 0,
                "max_retries": Config.MAX_RETRIES
            }

            final_state = st.session_state.graph_app.invoke(initial_state)
            st.session_state.plan_result = final_state
            st.session_state.anim_running = False
            st.session_state.anim_frame = 0
            st.session_state.anim_data = None

            if final_state['validation_status'] == 'SAFE':
                st.success(f"规划完成！(尝试 {final_state['retry_count']} 次)")
            else:
                st.warning(f"路径有风险：{final_state.get('validation_error', '')}")

    # 初始化动画
    if st.button("▶️ 开始动画", key="btn_anim") and not st.session_state.anim_running:
        if st.session_state.plan_result and st.session_state.plan_result.get('waypoints'):
            # 初始化动画数据
            st.session_state.anim_data = {
                'vessel': VesselMock(x=start_x, y=start_y, speed=own_speed, radius=own_radius),
                'dyn_vessels': [
                    VesselMock(x=v['x'], y=v['y'], heading=v['heading'], speed=v['speed'], radius=v['radius'])
                    for v in st.session_state.dynamic_vessels_init
                ],
                'waypoints': st.session_state.plan_result['waypoints'],
                'current_wp': 0,
                'collision': False,
                'collision_type': ''
            }
            st.session_state.anim_frame = 0
            st.session_state.anim_total = len(st.session_state.plan_result['waypoints']) * 20
            st.session_state.anim_running = True
            st.rerun()
        else:
            st.warning("请先生成规划！")

    if st.button("⏹️ 停止动画", key="btn_stop"):
        st.session_state.anim_running = False
        st.session_state.anim_frame = 0
        st.rerun()

# 主界面
col1, col2 = st.columns([1, 2])

with col1:
    if st.session_state.plan_result:
        res = st.session_state.plan_result
        st.info(res.get('explanation', '无解释'))
        st.success(f"验证状态：{res.get('validation_status', 'UNKNOWN')}")

        if st.session_state.anim_running:
            st.warning(f"🔄 动画播放中... {st.session_state.anim_frame}/{st.session_state.anim_total}")
        elif st.session_state.anim_frame > 0:
            st.success(f"✅ 动画完成")

with col2:
    st.subheader("海图监控")

    # 获取动画数据
    anim_data = st.session_state.get('anim_data', None)

    # 构建基础图表
    fig = go.Figure()
    fig.update_layout(
        xaxis=dict(range=[-100, 100], title="X (m)", showgrid=True),
        yaxis=dict(range=[-100, 100], title="Y (m)", scaleanchor="x", scaleratio=1),
        width=700,
        height=500,
        plot_bgcolor='lightblue',
        showlegend=True
    )

    # 绘制障碍物
    for i, obs in enumerate(obstacles):
        theta = [j * 2 * math.pi / 50 for j in range(51)]
        circle_x = [obs[0] + obs[2] * math.cos(t) for t in theta]
        circle_y = [obs[1] + obs[2] * math.sin(t) for t in theta]
        fig.add_trace(go.Scatter(
            x=circle_x, y=circle_y, fill='toself',
            fillcolor='rgba(255,0,0,0.3)', line=dict(color='red'),
            mode='lines', name=f'障碍物{i + 1}'
        ))

    # 绘制规划路径
    if st.session_state.plan_result and 'waypoints' in st.session_state.plan_result:
        waypoints = st.session_state.plan_result['waypoints']
        if waypoints:
            path_x = [p['x'] for p in waypoints]
            path_y = [p['y'] for p in waypoints]
            fig.add_trace(go.Scatter(
                x=path_x, y=path_y, mode='lines+markers',
                line=dict(color='green', width=3), marker=dict(size=5),
                name='规划路径'
            ))

    # 动画模式
    if st.session_state.anim_running and anim_data:
        vessel = anim_data['vessel']
        dyn_vessels = anim_data['dyn_vessels']
        waypoints = anim_data['waypoints']

        # 执行一帧
        if not anim_data['collision'] and anim_data['current_wp'] < len(waypoints):
            target = waypoints[anim_data['current_wp']]
            reached = vessel.update_position(target['x'], target['y'], speed=own_speed)

            # 更新来船
            for dv in dyn_vessels:
                dv.update_dynamic_position()

            # 碰撞检测
            for obs in obstacles:
                dist = math.sqrt((vessel.x - obs[0]) ** 2 + (vessel.y - obs[1]) ** 2)
                if dist < obs[2] + vessel.radius:
                    anim_data['collision'] = True
                    anim_data['collision_type'] = "障碍物"
                    break

            if not anim_data['collision']:
                for dv in dyn_vessels:
                    dist = math.sqrt((vessel.x - dv.x) ** 2 + (vessel.y - dv.y) ** 2)
                    if dist < vessel.radius + dv.radius:
                        anim_data['collision'] = True
                        anim_data['collision_type'] = "来船"
                        break

            if reached:
                anim_data['current_wp'] += 1
                if anim_data['current_wp'] >= len(waypoints):
                    st.session_state.anim_running = False

            # 更新帧数
            st.session_state.anim_frame += 1

            # 添加本船
            fig.add_trace(go.Scatter(
                x=[vessel.x], y=[vessel.y], mode='markers+text',
                marker=dict(color='blue', size=20, symbol='triangle-up'),
                text=['本船'], textposition='top center',
                name='本船'
            ))

            # 添加来船
            for j, dv in enumerate(dyn_vessels):
                fig.add_trace(go.Scatter(
                    x=[dv.x], y=[dv.y], mode='markers+text',
                    marker=dict(color='orange', size=15, symbol='triangle-right'),
                    text=[f'来船{j + 1}'], textposition='top center',
                    name=f'来船{j + 1}'
                ))

            # 更新标题
            fig.update_layout(
                title=f"位置：({vessel.x:.1f}, {vessel.y:.1f}) | 航点：{anim_data['current_wp'] + 1}/{len(waypoints)}"
            )

            # 显示图表（每帧唯一 key）
            st.plotly_chart(fig, use_container_width=True, key=f"frame_{st.session_state.anim_frame}")

            # 触发下一帧
            if st.session_state.anim_running:
                time.sleep(0.1)
                st.rerun()
            else:
                st.success("✅ 动画完成")

        # 碰撞处理
        if anim_data['collision']:
            st.session_state.anim_running = False
            st.error(f"⚠️ 碰撞检测！({anim_data['collision_type']})")

    else:
        # 静态显示
        if st.session_state.plan_result and 'waypoints' in st.session_state.plan_result:
            fig.add_trace(go.Scatter(
                x=[start_x], y=[start_y], mode='markers+text',
                marker=dict(color='blue', size=20, symbol='triangle-up'),
                text=['本船'], textposition='top center',
                name='本船'
            ))

            for i, v in enumerate(st.session_state.dynamic_vessels_init):
                fig.add_trace(go.Scatter(
                    x=[v['x']], y=[v['y']], mode='markers+text',
                    marker=dict(color='orange', size=15, symbol='triangle-right'),
                    text=[f'来船{i + 1}'], textposition='top center',
                    name=f'来船{i + 1}'
                ))

        st.plotly_chart(fig, use_container_width=True, key="static_chart")
