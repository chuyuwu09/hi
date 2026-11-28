"""
有限狀態機 (Finite State Machine, FSM)
管理桌面寵物狀態、優先順序、過渡條件與影格播放進度
"""
import time
from typing import Dict, Any, Optional, Callable

class State:
    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.fps = config.get("fps", 8)
        self.loop = config.get("loop", True)
        self.next_state = config.get("next", "idle")
        self.priority = config.get("priority", 10)
        self.description = config.get("description", name)
        self.allow_roam = config.get("allow_roam", False)
        self.interruptible = config.get("interruptible", True)
        self.duration = config.get("duration", 0.0) # 0 代表由影格數決定

class StateMachine:
    def __init__(self, actions_config: Dict[str, Any], default_state: str = "idle"):
        self.states: Dict[str, State] = {}
        for name, cfg in actions_config.items():
            self.states[name] = State(name, cfg)
            
        self.current_state_name: str = default_state if default_state in self.states else "idle"
        self.previous_state_name: Optional[str] = None
        
        self.frame_index: int = 0
        self.frame_timer: float = 0.0
        self.state_enter_time: float = time.time()
        
        # 狀態變更回呼函式 (state_name, from_state) -> None
        self.on_state_changed: Optional[Callable[[str, Optional[str]], None]] = None

    @property
    def current_state(self) -> State:
        return self.states.get(self.current_state_name, State(self.current_state_name, {}))

    def transition_to(self, new_state_name: str, force: bool = False) -> bool:
        """嘗試切換至新狀態，會先檢查優先權與可中斷性"""
        if new_state_name not in self.states:
            return False
            
        if new_state_name == self.current_state_name and not force:
            return False

        new_state = self.states[new_state_name]
        curr_state = self.current_state

        if not force:
            # 優先權檢查
            if new_state.priority < curr_state.priority:
                return False
            if not curr_state.interruptible and curr_state.loop is False:
                return False

        self.previous_state_name = self.current_state_name
        self.current_state_name = new_state_name
        self.frame_index = 0
        self.frame_timer = 0.0
        self.state_enter_time = time.time()

        if self.on_state_changed:
            self.on_state_changed(self.current_state_name, self.previous_state_name)
        return True

    def update(self, dt: float, total_frames: int) -> bool:
        """更新狀態機時間與影格進度，回傳是否重繪"""
        curr = self.current_state
        fps = max(1, curr.fps)
        frame_interval = 1.0 / fps

        self.frame_timer += dt
        need_redraw = False

        if total_frames > 0 and self.frame_timer >= frame_interval:
            steps = int(self.frame_timer // frame_interval)
            self.frame_timer %= frame_interval

            new_frame = self.frame_index + steps
            if new_frame < total_frames:
                self.frame_index = new_frame
                need_redraw = True
            else:
                if curr.loop:
                    self.frame_index = new_frame % total_frames
                    need_redraw = True
                else:
                    # 單次動畫結束，切換至接續狀態
                    self.frame_index = total_frames - 1
                    next_st = curr.next_state or "idle"
                    self.transition_to(next_st, force=True)
                    return True

        return need_redraw
