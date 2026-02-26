import math


class VesselMock:
    """船舶运动模型"""

    def __init__(self, x=0, y=0, heading=0, speed=1.0, radius=5.0):
        self.x = x
        self.y = y
        self.heading = heading  # 航向角 (度)
        self.speed = speed  # 速度 (m/s)
        self.radius = radius  # 船舶半径 (m)
        self.path_history = [(x, y)]

    def update_position(self, target_x, target_y, speed=None):
        """更新位置"""
        if speed is None:
            speed = self.speed

        dx = target_x - self.x
        dy = target_y - self.y
        dist = math.sqrt(dx ** 2 + dy ** 2)

        if dist < 0.5:
            self.x, self.y = target_x, target_y
            return True

        move_dist = min(speed, dist)
        self.x += (dx / dist) * move_dist
        self.y += (dy / dist) * move_dist
        self.heading = math.degrees(math.atan2(dy, dx))
        self.path_history.append((self.x, self.y))
        return False

    def update_dynamic_position(self, heading=None, speed=None):
        """动态来船位置更新（按航向和速度移动）"""
        if heading is None:
            heading = self.heading
        if speed is None:
            speed = self.speed

        heading_rad = math.radians(heading)
        self.x += speed * math.cos(heading_rad)
        self.y += speed * math.sin(heading_rad)
        self.heading = heading
        self.path_history.append((self.x, self.y))

    def check_collision(self, obstacles, safety_margin=0.0):
        """检查是否与障碍物碰撞"""
        for obs in obstacles:
            if len(obs) >= 3:
                dist = math.sqrt((self.x - obs[0]) ** 2 + (self.y - obs[1]) ** 2)
                min_allowed = obs[2] + safety_margin
                if dist < min_allowed:
                    return True, f"Collision with obstacle at ({obs[0]}, {obs[1]})"
        return False, None

    def check_vessel_collision(self, other_vessel, safety_margin=0.0):
        """检查是否与其他船舶碰撞"""
        dist = math.sqrt((self.x - other_vessel.x) ** 2 + (self.y - other_vessel.y) ** 2)
        min_allowed = self.radius + other_vessel.radius + safety_margin
        if dist < min_allowed:
            return True, f"Collision with vessel at ({other_vessel.x}, {other_vessel.y})"
        return False, None

    def get_state(self):
        return {"x": self.x, "y": self.y, "heading": self.heading, "speed": self.speed}
