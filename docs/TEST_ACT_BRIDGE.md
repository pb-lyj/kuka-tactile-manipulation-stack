# ACT Bridge 测试指南

## 测试架构
```
模拟数据发布器 → ACT Bridge → ACT Server (Python 3.8)
    ↓                  ↓              ↓
/forces_l         ZMQ Client      推理服务器
/forces_r           ↓                ↓
/lbr/state/pose   推理请求      返回动作序列
                    ↓
                /ab_action (目标位姿)
```

## 测试步骤

### Terminal 1: 启动ACT推理服务器
```bash
cd <PATH_TO_WORKSPACE>/inference_servers
conda run -n act_py38 python act_inference_server.py
```

等待看到：
```
✅ 服务器启动成功
   监听端口: tcp://*:5555

等待ROS2桥接节点连接...
```

### Terminal 2: 启动模拟数据发布器
```bash
cd <PATH_TO_KUKA_WS>
source install/setup.zsh
ros2 run haptic mock_data
```

应该看到：
```
模拟数据发布器启动
  /forces_l: 30Hz
  /forces_r: 30Hz
  /lbr/state/pose: 100Hz
已发布 30 帧触觉数据
```

### Terminal 3: 启动ACT Bridge节点
```bash
cd <PATH_TO_KUKA_WS>
source install/setup.zsh
ros2 run haptic act_bridge
```

或使用测试脚本：
```bash
./test_act_bridge.sh
```

### Terminal 4: 监控输出话题（可选）
```bash
# 监控动作命令
ros2 topic echo /ab_action

# 查看话题频率
ros2 topic hz /ab_action

# 查看话题信息
ros2 topic info /ab_action
```

## 预期结果

### ACT Server输出
```
[统计] 请求数: 10, 平均推理: 31.2ms, 最大: 35.1ms
```

### ACT Bridge输出
```
✅ 传感器数据已初始化

统计 [过去5秒]:
  推理: 50次, 平均: 32.1ms
  发布: 500次
  Chunk缓冲: 10/10
```

### /ab_action话题
- 频率: ~10Hz
- 格式: geometry_msgs/msg/Pose
- 内容: position(x,y,z) + orientation(固定为0,1,0,0)

## 验证检查清单

- [ ] ACT服务器成功启动（端口5555）
- [ ] 模拟数据正常发布（30Hz触觉，100Hz位姿）
- [ ] ACT Bridge成功连接服务器
- [ ] 传感器数据初始化完成
- [ ] 推理请求成功（统计显示推理次数增加）
- [ ] /ab_action话题正常发布（~10Hz）
- [ ] 推理时间合理（<50ms）
- [ ] Chunk缓冲区正常填充（达到k_ensemble）

## 调试命令

```bash
# 查看所有活动话题
ros2 topic list

# 查看节点信息
ros2 node info /act_bridge_node

# 检查端口占用
lsof -i:5555

# 查看ROS2日志
ros2 run haptic act_bridge --ros-args --log-level debug
```

## 常见问题

### 1. "ACT服务器未运行"
**解决**: 确保Terminal 1中ACT服务器已启动

### 2. "ZMQ通信错误"
**解决**: 
- 检查端口5555是否被占用
- 确认服务器地址: tcp://localhost:5555

### 3. "传感器数据未初始化"
**解决**: 
- 确保模拟数据发布器正在运行
- 检查话题名称是否正确：/forces_l, /forces_r, /lbr/state/pose

### 4. "推理时间过长"
**解决**: 
- 检查GPU是否可用
- 降低控制频率参数

## 性能优化参数

编辑act_bridge启动参数：
```bash
ros2 run haptic act_bridge --ros-args \
    -p control_rate:=10.0 \      # 控制频率（Hz）
    -p k_ensemble:=10 \           # Ensemble窗口大小
    -p temporal_ensemble:=true    # 是否启用temporal ensemble
```

## 测试完成标准

✅ 所有终端无错误输出
✅ 推理频率稳定在10Hz
✅ 推理时间<50ms
✅ /ab_action话题数据合理（位姿变化平滑）
✅ 系统运行5分钟以上无崩溃
