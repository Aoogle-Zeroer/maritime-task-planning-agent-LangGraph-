from typing import TypedDict, List, Dict, Any, Optional


class AgentState(TypedDict):
    """LangGraph 共享状态"""
    # 输入信息
    start_pos: List[float]
    end_pos: List[float]
    obstacles: List[List[float]]  # [x, y, radius]
    vessels: List[Dict[str, float]]  # 动态来船 [{"x": float, "y": float, "heading": float, "speed": float}, ...]
    user_instruction: str
    own_speed: float  # 本船速度

    # 规划输出
    waypoints: List[Dict[str, float]]
    explanation: str
    validation_status: str  # 'SAFE', 'RISKY', 'FAILED'

    # 流程控制
    messages: List[Dict[str, str]]
    validation_error: Optional[str]
    retry_count: int
    max_retries: int
