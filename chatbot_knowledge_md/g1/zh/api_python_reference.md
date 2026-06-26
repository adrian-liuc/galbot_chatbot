# Python API 参考 - G1 机器

- **[GalbotRobot](#module-galbotrobot)**: 核心机器人控制模块。用于机器人连接、生命周期管理、关节控制、传感器数据查询和硬件状态监控。
- **[GalbotMotion](#module-galbotmotion)**: 运动规划与执行模块。用于笛卡尔空间/关节空间运动、轨迹规划、逆运动学和全身控制。
- **[GalbotNavigation](#module-galbotnavigation)**: 移动导航模块。用于移动底盘定位、地图构建、路径规划和自主移动。
- **[GalbotPerception](#module-galbotperception)**: 端侧感知模块（仅G1）。加载视觉模型、运行推理，并读取结构化结果（如立体深度）；与GalbotRobot传感器API配合使用。
- **[Types & Enums](#module-types-enums)**: 数据结构、枚举与状态类型。本节用于查询类型定义、传感器类型、错误码及其他模块使用的数据结构。

---

<a id="module-galbotrobot"></a>

## 核心机器人控制 {#galbotrobot-class}

<small>Galbot 人形机器人的主机器人控制界面。

此类提供了用于控制 Galbot 机器人的单例接口。它支持： 关节位置和轨迹控制末端执行器控制（夹具和吸盘） 移动基座速度控制传感器数据采集（IMU、相机、LiDAR、超声波） 坐标系转换系统生命周期管理使用 GalbotRobot::get_instance(MachineType) 获取特定平台 (G1/S1) 的参考。除非另有说明，所有角度均以弧度为单位。除非另有说明，所有线性距离均以米为单位。除非另有说明，所有时间戳均以纳秒为单位。</small>

### 获取控制器权限 {#galbotrobot-acquire_controller-function}

```python
def acquire_controller(controller_name: str) -> ControlStatus
```

<small>获取硬件控制权限。

请求指定控制器接管硬件控制。该操作与 switch_controller 使用同一套 WBCS 切换请求机制。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `controller_name` | str | 需要传参 | 控制器名称字符串，例如 "left_arm_pvt_ctrl"。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示获取操作的成功或失败 |

### 检查轨迹执行状态 {#galbotrobot-check_trajectory_execution_status-function}

```python
def check_trajectory_execution_status(
    joint_groups: Sequence[str] = []
) -> list[TrajectoryControlStatus]
```

<small>获取指定关节组的轨迹执行状态。

查询指定关节组的轨迹当前执行状态。这对于在非阻塞执行模式下监视轨迹进度很有用。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `joint_groups` | Sequence[str] | `[]` | 关节组列表 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[[TrajectoryControlStatus](#trajectorycontrolstatus-enum)] | 轨迹控制状态列表：轨迹执行状态列表。 |

### 清除末端执行器命令 {#galbotrobot-clear_end_effector_command-function}

```python
def clear_end_effector_command() -> ControlStatus
```

<small>清除 WBC 末端执行器任务命令。

清除已发布到 WBC 通道的末端执行器任务轨迹命令。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，表示命令发布结果。 |

### 销毁 {#galbotrobot-destroy-function}

```python
def destroy() -> None
```

<small>清理系统资源。

执行机器人控制系统资源的最终清理，包括中间件连接、传感器接口和通信通道。这是关闭序列的最后一步：request_shutdown() -> wait_for_shutdown() -> destroy()。

此方法应在程序结束时调用一次。调用 destroy() 后，SDK 进入终态，无法在同一进程重新初始化。如需再次使用，请退出当前进程并启动新进程。</small>

### 执行关节轨迹 {#galbotrobot-execute_joint_trajectory-function}

```python
def execute_joint_trajectory(trajectory: Trajectory, is_blocking: bool = True) -> ControlStatus
```

<small>执行预先规划的关节轨迹。

执行由路径点组成的轨迹，每个路径点都关联着关节位置、速度和时间信息。轨迹控制器在路径点之间进行插值，以生成平滑的运动。

对于标准关节（头部、腿部、手臂），当前版本中只有位置有效；速度、加速度和力度目前被忽略。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `trajectory` | [Trajectory](#trajectory-class) | 需要传参 | 轨迹数据结构，包含路点和时序信息。必须指定 trajectory.joint_groups 或 trajectory.joint_names；如果两者都为空，则返回 INVALID_INPUT。 |
| `is_blocking` | bool | `True` | 是否阻塞等待完成 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示轨迹执行/提交的成功或失败 |

!!! warning
    每个 TrajectoryPoint.joint_command_vec 的顺序必须与 trajectory.joint_names 定义的关节顺序或 trajectory.joint_groups 的展开顺序一致。

!!! warning
    对于逐帧模型推理输出，建议使用命令流式接口（set_joint_commands / set_joint_commands_batch），而不是反复重新提交完整轨迹。

### 获取当前控制器 {#galbotrobot-get_active_controller-function}

```python
def get_active_controller(group_name: str) -> str
```

<small>获取指定关节组的活动控制器名称。

返回当前 SDK 实例记录的该关节组控制器。该值会以模型默认控制器初始化，并在 SDK 控制器管理接口成功调用后更新。若控制已释放或该关节组无已知控制器，则返回 "CONTROLLER_NAME_NUM"。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `group_name` | str | 需要传参 | 要查询的关节组名称。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| str | std::string：当前 SDK 实例已知的活动控制器名称。 |

### 获取电池管理信息 {#galbotrobot-get_bms_information-function}

```python
def get_bms_information() -> dict
```

<small>获取BMS（电池管理系统）信息。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| dict | 共享指针，包含电池信息 |

### 获取相机内参 {#galbotrobot-get_camera_intrinsic-function}

```python
def get_camera_intrinsic(camera_id: SensorType) -> dict
```

<small>获取相机内参。

获取指定相机的内参，包括焦距、主点、畸变系数等。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `camera_id` | [SensorType](#sensortype-enum) | 需要传参 | RGB相机ID |

**返回值**

| 类型 | 描述 |
| --- | --- |
| dict | 字典：包含相机内参。- header: 消息头（带时间戳和帧信息） - height: 图像高度（像素） - width: 图像宽度（像素） - distortion_model: 畸变模型，如 "plumb_bob" - D: 畸变系数（浮点数列表） - K: 相机内参矩阵（9个浮点数列表） - binning_x: 水平像素合并因子 - binning_y: 垂直像素合并因子 - roi: 感兴趣区域（整数列表） - camera_type: 相机类型。失败时返回空字典。 |

!!! note
    相机传感器必须在初始化期间通过 enable_sensor_set 启用。

### 获取深度图像数据 {#galbotrobot-get_depth_data-function}

```python
def get_depth_data(camera_id: SensorType) -> dict
```

<small>从指定相机获取最新的深度图像。

检索指定深度相机捕获的最新深度图像。深度值通常表示距相机传感器的距离。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `camera_id` | [SensorType](#sensortype-enum) | 需要传参 | RGB相机ID |

**返回值**

| 类型 | 描述 |
| --- | --- |
| dict | 字典：包含以下键：- header: 消息头（带时间戳和帧信息） - format: 图像格式，如 "depth16" 或其他 - depth_scale: 深度缩放因子 - height: 图像高度（像素） - width: 图像宽度（像素） - data: 压缩深度图像二进制数据（字节）。失败时返回空字典。 |

!!! note
    相机传感器必须在初始化期间通过 enable_sensor_set 启用。

!!! note
    深度值通常以毫米（mm）或米（m）为单位。

### 获取设备信息 {#galbotrobot-get_device_information-function}

```python
def get_device_information() -> dict
```

<small>获取设备信息。

检索基本设备信息，包括设备型号、序列号、固件版本、硬件版本和制造商。此信息用于设备管理、版本控制、系统诊断和设备识别。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| dict | 返回设备信息的共享指针，包含型号、序列号、固件版本、硬件版本和厂商信息。若读取失败，返回空指针。 |

### 获取灵巧手状态 {#galbotrobot-get_dexhand_state-function}

```python
def get_dexhand_state(end_effector: str, dexhand_type: DexHandType = ...) -> Any
```

<small>获取当前灵巧手状态。

检索灵巧手反馈到 dexhand_state。对于 INSPIRE 和 BRAINCO，仅填充 dexhand_state.joint_state，force_sensor_map 为空。对于 SHARPA，填充完整关节状态以及可用的命名力传感器数据。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `end_effector` | str | 需要传参 | 灵巧手名称，例如 "left_dexhand" 或 "right_dexhand"。 |
| `dexhand_type` | [DexHandType](#dexhandtype-enum) | `...` | 灵巧手型号类型（可选，默认：INSPIRE）。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| Any | DexhandState（灵巧手状态） | None: Dexhand state on success (use .joint_state; .force_sensor_map for Sharpa), otherwise None. |

### 获取力传感器数据 {#galbotrobot-get_force_sensor_data-function}

```python
def get_force_sensor_data(sensor_type: GalbotOneFoxtrotSensor) -> dict
```

<small>获取力/扭矩传感器数据。

从指定的力/扭矩传感器检索最新测量值。这些传感器通常安装在手腕或末端执行器上，用于接触力监测和合规性控制。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `sensor_type` | [GalbotOneFoxtrotSensor](#galbotonefoxtrotsensor-enum) | 需要传参 | 力传感器类型 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| dict | 返回力传感器数据的共享指针，包含力向量 `[fx, fy, fz]`、力矩向量 `[tx, ty, tz]` 以及时间戳。若传感器未启用或读取失败，返回空指针。 |

!!! note
    力传感器必须在初始化期间通过 enable_sensor_set 启用。

### 获取坐标系名称 {#galbotrobot-get_frame_names-function}

```python
def get_frame_names() -> list[str]
```

<small>获取 TF 树中所有可用的坐标系名称。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[str] | 所有可用坐标系名称列表。 |

### 获取夹爪状态 {#galbotrobot-get_gripper_state-function}

```python
def get_gripper_state(end_effector: str) -> GripperState
```

<small>获取指定夹爪的当前状态。

返回夹爪的位置、速度、受力以及运动状态估计信息。

`GripperState.is_moving` 基于时间窗口判定：若在内部窗口内未检测到有效开合变化，则该值会变为 `false`。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `end_effector` | str | 需要传参 | 要查询的夹爪关节组名称（例如 `left_gripper`、`right_gripper`）。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [GripperState](#gripperstate-class) | 返回夹爪状态的共享指针；若读取失败，返回 nullptr。 |

### 获取IMU数据 {#galbotrobot-get_imu_data-function}

```python
def get_imu_data(sensor_id: SensorType) -> dict
```

<small>获取 IMU（惯性测量单元）传感器数据。

检索最新的 IMU 测量值，包括线性加速度、角速度和方向估计。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `sensor_id` | [SensorType](#sensortype-enum) | 需要传参 | 传感器ID |

**返回值**

| 类型 | 描述 |
| --- | --- |
| dict | 字典：包含以下键：- timestamp_ns: 时间戳（纳秒） - accel: 加速度 Vector3 {"x": float, "y": float, "z": float} - gyro: 陀螺仪 Vector3 {"x": float, "y": float, "z": float} - magnet: 磁力计 Vector3 {"x": float, "y": float, "z": float}。失败时返回空字典。 |

!!! note
    IMU 传感器必须在初始化期间通过 enable_sensor_set 启用。

!!! note
    加速度以米每二次方秒（m/s²）为单位。

!!! note
    角速度以弧度每秒（rad/s）为单位。

### 获取关节组名称 {#galbotrobot-get_joint_group_names-function}

```python
def get_joint_group_names() -> list[str]
```

<small>获取机器人可用的关节组名称。

检索机器人运动学配置中定义的所有关节组名称。这对于在运行时发现可用的控制组很有用。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[str] | 关节组名称向量，或如果检索失败则为空向量 |

### 获取关节名称 {#galbotrobot-get_joint_names-function}

```python
def get_joint_names(only_active_joint: bool = True, joint_groups: Sequence[str] = []) -> list[str]
```

<small>通过组名获取机器人关节名称。

检索属于指定关节组的关节名称。这对于在设置关节位置时确定正确的顺序很有用。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `only_active_joint` | bool | `True` | 是否仅返回主动关节 |
| `joint_groups` | Sequence[str] | `[]` | 关节组列表 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[str] | 返回关节名称列表，顺序取决于参数配置 |

### 获取关节位置 {#galbotrobot-get_joint_positions-function}

```python
def get_joint_positions(
    joint_groups: Sequence[str] = [],
    joint_names: Sequence[str] = []
) -> list[float]
```

<small>获取关节位置</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `joint_groups` | Sequence[str] | `[]` | 关节组列表 |
| `joint_names` | Sequence[str] | `[]` | 关节名称列表 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[float] | 当前关节角度向量（弧度） |

!!! note
    返回顺序：指定 joint_names 时，按 joint_names 的精确顺序返回。仅指定 joint_groups 时，按关节组定义顺序返回。两者均为空时，按机器类型相关的本体关节顺序返回：G1 为 chassis、head、left_arm、right_arm、leg；S1 为 torso、head、left_arm、right_arm。

### 获取关节状态 {#galbotrobot-get_joint_states-function}

```python
def get_joint_states(
    joint_groups: Sequence[str] = [],
    joint_names: Sequence[str] = []
) -> list[JointState]
```

<small>获取关节状态</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `joint_groups` | Sequence[str] | `[]` | 关节组名称列表 |
| `joint_names` | Sequence[str] | `[]` | 具体关节名称列表，优先于 joint_groups |

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[[JointState](#jointstate-class)] | List[JointState]：对应关节的实时状态数据。<br><br>注意返回顺序：指定 joint_names 时，按 joint_names 的精确顺序返回；仅指定 joint_groups 时，按关节组定义顺序返回；两者均为空时，按机器类型相关的本体关节顺序返回，G1 为 chassis、head、left_arm、right_arm、leg，S1 为 torso、head、left_arm、right_arm。 |

!!! note
    返回顺序：指定 joint_names_vec 时，按 joint_names_vec 的精确顺序返回。仅指定 joint_group_vec 时，按关节组定义顺序返回。两者均为空时，按机器类型相关的本体关节顺序返回：G1 为 chassis、head、left_arm、right_arm、leg；S1 为 torso、head、left_arm、right_arm。

### 获取激光雷达数据 {#galbotrobot-get_lidar_data-function}

```python
def get_lidar_data(sensor_id: SensorType) -> dict
```

<small>获取最新的激光雷达点云数据。

检索指定 LiDAR 传感器捕获的最新 3D 点云。每个点通常包含 (x, y, z) 坐标和可选的强度值。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `sensor_id` | [SensorType](#sensortype-enum) | 需要传参 | 传感器ID |

**返回值**

| 类型 | 描述 |
| --- | --- |
| dict | 字典：包含点云数据字段和二进制点数据。失败时返回空字典。 |

!!! note
    LiDAR 传感器必须在初始化期间通过 enable_sensor_set 启用。

### 获取日志信息 {#galbotrobot-get_log_information-function}

```python
def get_log_information(timewindow_s: SupportsInt, log_level: LogLevel) -> dict
```

<small>获取日志信息。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `timewindow_s` | SupportsInt | 需要传参 | 时间窗口（秒） |
| `log_level` | [LogLevel](#loglevel-enum) | 需要传参 | 日志级别 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| dict | 共享指针，包含日志信息 |

### 获取里程计数据 {#galbotrobot-get_odom-function}

```python
def get_odom() -> dict
```

<small>获取机器人里程信息。

从里程计系统检索机器人当前的姿态和速度估计。里程计通常融合车轮编码器、IMU 和其他本体感觉传感器。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| dict | 返回里程计数据的共享指针，包含位置、姿态、线速度、角速度与时间戳。若里程计不可用，返回空指针。 |

### 获取RGB图像数据 {#galbotrobot-get_rgb_data-function}

```python
def get_rgb_data(camera_id: SensorType) -> dict
```

<small>从指定相机获取最新的 RGB 图像。

检索指定 RGB 相机捕获的最新彩色图像。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `camera_id` | [SensorType](#sensortype-enum) | 需要传参 | RGB相机ID |

**返回值**

| 类型 | 描述 |
| --- | --- |
| dict | 字典：包含以下键：- header: 消息头（带时间戳和帧信息） - format: 图像格式，如 "jpeg" 或 "png" - data: 压缩图像二进制数据（字节）。失败时返回空字典。 |

!!! note
    相机传感器必须在初始化期间通过 enable_sensor_set 启用。

### 获取传感器外参 {#galbotrobot-get_sensor_extrinsic-function}

```python
def get_sensor_extrinsic(sensor_id: SensorType, reference_frame: str = 'base_link') -> tuple
```

<small>获取传感器外参。

检索指定传感器的外部参数，包括相对于机器人基础坐标系的旋转和平移向量。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `sensor_id` | [SensorType](#sensortype-enum) | 需要传参 | 传感器ID |
| `reference_frame` | str | `'base_link'` | 参考坐标系 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 包含以下内容的 Pair：- 7 个 double 的向量，表示变换 [x, y, z, qx, qy, qz, qw]，其中 (x, y, z) 为平移（米），(qx, qy, qz, qw) 为四元数方向 - 变换有效时的时间戳（纳秒）。如果检索失败则返回空向量，时间戳为 0。 |

!!! note
    传感器必须在初始化期间通过 enable_sensor_set 启用。

### 获取吸盘状态 {#galbotrobot-get_suction_cup_state-function}

```python
def get_suction_cup_state(end_effector: str) -> SuctionCupState
```

<small>获取当前吸盘状态。

检索指定吸盘的当前状态，包括激活状态和真空压力测量。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `end_effector` | str | 需要传参 | 吸盘末端执行器 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [SuctionCupState](#suctioncupstate-class) | 返回吸盘状态的共享指针；若读取失败，返回 nullptr。 |

### 获取同步观测数据 {#galbotrobot-get_synced_observation-function}

```python
def get_synced_observation(
    cameras: Sequence[SensorType],
    with_joint_state: bool = True
) -> SyncedObservation
```

<small>获取按相机时间戳对齐的同步观测数据。

以 cameras 中的第一个传感器作为锚点。锚定相机取最新帧，其他相机从内部缓冲区中按最近邻时间戳匹配。如果 with_joint_state 为 true，则按同一锚点时间戳返回最近邻关节状态。返回的 joint_state->joint_state_vec 中每个条目都包含 joint_name，便于调用方识别每个关节状态样本的语义。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `cameras` | Sequence[[SensorType](#sensortype-enum)] | 需要传参 | 要进行同步的相机列表。cameras[0] 为锚定相机，且必须已启用。 |
| `with_joint_state` | bool | `True` | 是否包含最近邻匹配的关节状态。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [SyncedObservation](#syncedobservation-class) | 同步观测数据的共享指针。成功时：rgb_data_map/depth_data_map 包含按时间戳对齐的相机帧；joint_state（请求时）包含带关节名称的最近邻关节状态样本。输入无效或数据获取失败时返回 nullptr。 | None:<br>- rgb_data_map: dict[SensorType, RgbData]<br>- depth_data_map: dict[SensorType, DepthData]<br>- joint_state: JointStateMessage \ | None<br>Returns None on failure. |

### 获取坐标变换 {#galbotrobot-get_transform-function}

```python
def get_transform(
    target_frame: str,
    source_frame: str,
    timestamp_ns: SupportsInt = 0,
    timeout_ms: SupportsInt = 100
) -> tuple
```

<small>查询坐标系变换（TF） 查询机器人TF树中两个坐标系之间的变换。

这用于在不同参考坐标系之间转换姿态和位置（例如，从相机坐标系到基坐标系，从末端执行器到世界坐标系）。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `target_frame` | str | 需要传参 | 目标坐标系 |
| `source_frame` | str | 需要传参 | 源坐标系 |
| `timestamp_ns` | SupportsInt | `0` | 时间戳（纳秒） |
| `timeout_ms` | SupportsInt | `100` | 超时时间（毫秒） |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 包含以下内容的 Pair：- 7 个 double 的向量，表示变换 [x, y, z, qx, qy, qz, qw]，其中 (x, y, z) 为平移（米），(qx, qy, qz, qw) 为四元数方向 - 变换有效时的时间戳（纳秒）。如果检索失败或超时则返回空向量，时间戳为 0。 |

### 获取超声波数据 {#galbotrobot-get_ultrasonic_data-function}

```python
def get_ultrasonic_data(ultrasonic_type: UltrasonicType) -> dict
```

<small>从指定的超声波传感器获取距离测量值。

从超声波距离传感器之一检索最新的距离测量值。机器人通常在其周边布置有多个超声波传感器。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `ultrasonic_type` | [UltrasonicType](#ultrasonictype-enum) | 需要传参 | 超声波传感器类型 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| dict | 返回超声波测距数据的共享指针（单位：米）；若传感器未启用或读取失败，返回 nullptr。 |

!!! note
    超声波传感器必须在初始化期间通过 enable_sensor_set 启用。

### 获取音量 {#galbotrobot-get_volume-function}

```python
def get_volume() -> float
```

<small>获取当前系统全局音量值。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| float | float：返回当前音量值，范围为 0.0 到 100.0 |

### 获取 WBC 末端执行器位姿 {#galbotrobot-get_wbc_end_effector_poses-function}

```python
def get_wbc_end_effector_poses() -> dict[str, list[float]]
```

<small>获取 WBC 末端执行器位姿。

返回 WBC 各末端执行器（左臂、右臂、头部）的当前位姿。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| dict[str, list[float]] | 字典映射，包含：<br>- `"lee_pose"`：左臂末端位姿 `[x, y, z, qx, qy, qz, qw]`<br>- `"ree_pose"`：右臂末端位姿 `[x, y, z, qx, qy, qz, qw]`<br>- `"head_pose"`：头部末端位姿 `[x, y, z, qx, qy, qz, qw]`<br>当失败或缺少键时，可能返回空条目或部分数据。 |

### 初始化 {#galbotrobot-init-function}

```python
def init(enable_sensor_set: Set[SensorType] = ..., enable_sync_mode: bool = False) -> bool
```

<small>初始化机器人控制系统。

初始化机器人硬件通信、中间件和传感器接口。为了优化资源使用，只有在 enable_sensor_set 中指定的传感器才会被初始化并可用于数据读取。

此方法应在程序启动时调用一次。在未调用 destroy() 的情况下多次调用不会报错，但只有第一次调用生效。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `enable_sensor_set` | Set[[SensorType](#sensortype-enum)] | `...` | 要启用的传感器集合，如果为空，则启用默认的传感器集合，仅指定所需传感器可减少启动时间和资源占用 |
| `enable_sync_mode` | bool | `False` | 是否启用内部同步缓冲区，用于按时间戳对齐的观测数据接口。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | 初始化成功返回 `true`，否则返回 `false`。 |

### 检查是否运行中 {#galbotrobot-is_running-function}

```python
def is_running() -> bool
```

<small>检查机器人控制系统是否正在运行。

查询机器人控制系统是否仍处于活动状态，或者是否已收到关闭信号（例如，SIGINT、SIGTERM）。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | 系统正常运行时返回 `true`，否则返回 `false`。 |

### 发布目标 {#galbotrobot-publish_target-function}

```python
def publish_target(target: SingoriXTarget) -> ControlStatus
```

<small>将目标发布到机器人控制系统，使目标可被运动规划模块使用。这是Python绑定版本。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `target` | [SingoriXTarget](#singorixtarget-class) | 需要传参 | 目标对象 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 无返回值 |

### 释放控制器权限 {#galbotrobot-release_controller-function}

```python
def release_controller(group_name: str = 'all') -> ControlStatus
```

<small>释放硬件权限。

控制硬件，释放关节。与 acquire_controller 相反。如果运行则隐式停止执行。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `group_name` | str | `'all'` | 要释放的关节组名称，支持的组：chassis（底盘）、legs（腿部）、head（头部）、left_arm（左臂）、right_arm（右臂）、gripper（夹爪）、suction_cup（吸盘）或 "all"（释放所有控制器） |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示释放操作的成功或失败 |

### 重新加载控制器 {#galbotrobot-reload_controller-function}

```python
def reload_controller(group_name: str = 'all') -> ControlStatus
```

<small>重新加载控制器。

重新初始化控制器。相当于一个完整的重启循环：停止->重置->启动。对于错误恢复或应用配置更改很有用。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `group_name` | str | `'all'` | 要重新加载的控制器组名称 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示重新加载操作的成功或失败 |

### 请求关机 {#galbotrobot-request_shutdown-function}

```python
def request_shutdown() -> None
```

<small>请求系统关闭。

发送关闭信号以启动系统正常关闭。这会触发已注册的退出回调并开始资源清理。作为关闭序列的第一步调用：request_shutdown() -> wait_for_shutdown() -> destroy()。</small>

### 请求目标 {#galbotrobot-request_target-function}

```python
def request_target(target: SingoriXTarget) -> ErrorInfo
```

<small>向机器人控制系统请求一个目标，用于运动规划和执行。这是Python绑定版本。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `target` | [SingoriXTarget](#singorixtarget-class) | 需要传参 | 目标对象 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ErrorInfo](#errorinfo-class) | 无返回值 | None: Error response payload or None when no valid response was received. |

### 设置底盘姿态 {#galbotrobot-set_base_pose-function}

```python
def set_base_pose(
    base_pose: Pose,
    is_blocking: bool = True,
    timeout_s: SupportsFloat = 15.0
) -> ControlStatus
```

<small>设置移动基础位姿命令。

命令机器人的移动底座移动到其参考坐标系中的指定姿态。这使用底盘姿态控制器（CHASSIS_POSE_CTRL）。当完整的 3D 姿态（位置 + 四元数方向）已经可用时，使用此重载。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `base_pose` | [Pose](#pose-class) | 需要传参 | 底盘目标姿态 |
| `is_blocking` | bool | `True` | 是否阻塞等待完成 |
| `timeout_s` | SupportsFloat | `15.0` | 超时时间（秒）。|

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示命令传输的成功或失败 |

### 设置底盘姿态 {#galbotrobot-set_base_pose-function}

```python
def set_base_pose(
    x: SupportsFloat,
    y: SupportsFloat,
    yaw: SupportsFloat,
    frame_id: str = 'odom',
    reference_frame_id: str = 'odom',
    is_blocking: bool = True,
    timeout_s: SupportsFloat = 15.0
) -> ControlStatus
```

<small>使用可选坐标系设置移动基础姿态（x、y、航向角）。

将此重载用于由所选坐标系中的 x/y/航向角定义的平面 2D 目标命令。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `x` | SupportsFloat | 需要传参 | X坐标（米） |
| `y` | SupportsFloat | 需要传参 | Y坐标（米） |
| `yaw` | SupportsFloat | 需要传参 | 航向角（弧度） |
| `frame_id` | str | `'odom'` | 坐标系ID |
| `reference_frame_id` | str | `'odom'` | 参考坐标系ID |
| `is_blocking` | bool | `True` | 是否阻塞等待完成 |
| `timeout_s` | SupportsFloat | `15.0` | 超时时间（秒）。|

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示命令传输的成功或失败 |

### 设置底盘姿态 {#galbotrobot-set_base_pose-function}

```python
def set_base_pose(
    x: SupportsFloat,
    y: SupportsFloat,
    yaw: SupportsFloat,
    frame_id: str,
    reference_frame_id: str,
    time_from_start_s: SupportsFloat,
    is_blocking: bool = True,
    timeout_s: SupportsFloat = 15.0
) -> ControlStatus
```

<small>使用明确的插值时间设置移动基础姿态（x、y、航向角）。

当必须通过 time_from_start_s 协调到达时间时，请使用此重载。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `x` | SupportsFloat | 需要传参 | X坐标（米） |
| `y` | SupportsFloat | 需要传参 | Y坐标（米） |
| `yaw` | SupportsFloat | 需要传参 | 航向角（弧度） |
| `frame_id` | str | 需要传参 | 坐标系ID |
| `reference_frame_id` | str | 需要传参 | 参考坐标系ID |
| `time_from_start_s` | SupportsFloat | 需要传参 | 预期到达时间（秒） |
| `is_blocking` | bool | `True` | 是否阻塞等待完成 |
| `timeout_s` | SupportsFloat | `15.0` | 超时时间（秒）。|

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示命令传输的成功或失败 |

### 设置底盘速度 {#galbotrobot-set_base_velocity-function}

```python
def set_base_velocity(
    linear_velocity: list[float],
    angular_velocity: list[float],
    duration_s: SupportsFloat = 0.0
) -> ControlStatus
```

<small>设置移动基础速度命令。

命令机器人的移动底座以指定的线速度和角速度移动。速度在机器人的基坐标系中表示。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `linear_velocity` | list[float] | 需要传参 | 线速度（米/秒），在底座坐标系中表示。<br>顺序：{vx, vy, vz}<br>- vx: X 方向线速度（前后）<br>- vy: Y 方向线速度（左右）<br>- vz: Z 方向线速度（垂直） |
| `angular_velocity` | list[float] | 需要传参 | 角速度（弧度/秒），在底座坐标系中表示。<br>顺序：{wx, wy, wz}<br>- wx: 绕 X 轴角速度（翻滚）<br>- wy: 绕 Y 轴角速度（俯仰）<br>- wz: 绕 Z 轴角速度（偏航） |
| `duration_s` | SupportsFloat | `0.0` | 持续时间（秒） |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示命令传输的成功或失败 |

### 设置灵巧手命令 {#galbotrobot-set_dexhand_command-function}

```python
def set_dexhand_command(
    end_effector: str,
    dexhand_command: Sequence[JointCommand],
    dexhand_type: DexHandType = ...,
    is_blocking: bool = True
) -> ControlStatus
```

<small>通过关节命令控制灵巧手。

使用关节命令向量控制灵巧手（位置、速度、力矩等）。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `end_effector` | str | 需要传参 | 要控制的灵巧手名称（例如 `left_dexhand`、`right_dexhand`）。 |
| `dexhand_command` | Sequence[[JointCommand](#jointcommand-class)] | 需要传参 | 每个灵巧手关节的命令向量。Inspire: [位置, 速度, 加速度, 力矩] 范围 [0-1000, 0-1000, , 0-1000]。BrainCo: [位置, 速度, 加速度, 力矩] 范围 [0-100, -100-100, , ]。Sharpa: 22 个关节命令 [位置, 速度, 加速度, 力矩]。 |
| `dexhand_type` | [DexHandType](#dexhandtype-enum) | `...` | 灵巧手型号。 |
| `is_blocking` | bool | `True` | 是否阻塞等待动作完成。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，表示命令发布结果。 |

### 设置末端执行器命令 {#galbotrobot-set_end_effector_command-function}

```python
def set_end_effector_command(
    poses: Sequence[list[float]],
    end_effector_frames: Sequence[str],
    reference_frames: Sequence[str] = []
) -> ControlStatus
```

<small>设置 WBC 末端执行器位姿命令（任务轨迹发布）。

poses 中每一行为 [x, y, z, qx, qy, qz, qw]（单位：米，四元数顺序 xyzw）。poses 与 end_effector_frames 的长度必须一致。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `poses` | Sequence[list[float]] | 需要传参 | 每个末端执行器对应一个位姿；每行格式为 [x, y, z, qx, qy, qz, qw]（单位：米，四元数顺序 xyzw）。 |
| `end_effector_frames` | Sequence[str] | 需要传参 | 每个位姿对应的目标坐标系 id（例如连杆名称）。 |
| `reference_frames` | Sequence[str] | `[]` | 每个位姿对应的参考坐标系。省略或传入 [] 时默认对所有位姿使用 "world"。否则长度必须与 poses 一致。常用值："world"（默认）。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，表示命令发布结果。 |

### 设置夹爪命令 {#galbotrobot-set_gripper_command-function}

```python
def set_gripper_command(
    end_effector: str,
    width_m: SupportsFloat,
    velocity_mps: SupportsFloat = 0.03,
    effort: SupportsFloat = 5,
    is_blocking: bool = True
) -> ControlStatus
```

<small>控制夹具张开宽度和力度。

命令夹具以受控的速度和最大夹持力移动到指定的开口宽度。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `end_effector` | str | 需要传参 | 要控制的夹爪关节组名称（例如 `left_gripper`、`right_gripper`）。 |
| `width_m` | SupportsFloat | 需要传参 | 目标夹爪开口宽度，单位为米（m），测量位置为夹爪指内表面之间的距离。G1 夹爪宽度范围为 0 至 0.12 m。S1 长行程夹爪宽度范围为 0 至 0.11 m。S1 短行程夹爪宽度范围为 0 至 0.076 m。 |
| `velocity_mps` | SupportsFloat | `0.03` | 夹爪闭合/打开速度，单位为米/秒 (m/s)。默认值：0.03 m/s。取值范围大于 0 且小于等于 0.2 m/s。 |
| `effort` | SupportsFloat | `5` | 最大抓取力，单位为牛顿米 (N·m)。此参数限制施加的扭矩，以防止对抓取物体造成损坏。取值范围大于 0 且小于等于 100。默认值：5 N·m。 |
| `is_blocking` | bool | `True` | 是否阻塞等待完成 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示夹爪命令的成功或失败 |

### 设置关节命令 {#galbotrobot-set_joint_commands-function}

```python
def set_joint_commands(
    joint_commands: Sequence[JointCommand],
    joint_groups: Sequence[str] = [],
    joint_names: Sequence[str] = [],
    time_from_start_s: SupportsFloat = 0.0
) -> ControlStatus
```

<small>设置用于高频流控制的底层关节指令。

适用于高频指令流（例如，逐帧模型推理输出）。

此 API 不会从当前/起始位置插值到第一个目标位置。控制器会尽可能快地驱动关节朝向每个指令目标位置。

对于标准关节（头部、腿部、手臂），当前版本中只有 [JointCommand](#jointcommand-struct)::position 有效；速度、加速度和力目前被忽略。

对于夹爪关节，位置字段表示夹爪宽度，速度和力字段均受支持且有效。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `joint_commands` | Sequence[[JointCommand](#jointcommand-class)] | 需要传参 | 关节命令列表 |
| `joint_groups` | Sequence[str] | `[]` | 要控制的关节组。支持的组：legs（腿部）、head（头部）、left_arm（左臂）、right_arm（右臂）、gripper（夹爪）、suction_cup（吸盘）。如果 joint_names 也为空，则不能为空，否则返回 INVALID_INPUT。 |
| `joint_names` | Sequence[str] | `[]` | 要控制的具体关节名称。此参数优先于 joint_groups。如果提供了 joint_names，则忽略 joint_groups。如果 joint_groups 也为空，则不能为空，否则返回 INVALID_INPUT。 |
| `time_from_start_s` | SupportsFloat | `0.0` | 执行将在 time_start_s 秒后开始。（可选，默认值：0.0） |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示命令传输的成功或失败 |

!!! warning
    尤其在第一条命令下发时，请避免当前关节角与目标关节角差值过大。角度突变可能导致运动过快并带来安全风险。

### 批量设置关节命令 {#galbotrobot-set_joint_commands_batch-function}

```python
def set_joint_commands_batch(trajectory: Trajectory) -> ControlStatus
```

<small>以批处理模式设置关节命令（非阻塞） 实时控制模式下设置多个关节命令轨迹点，支持一次性提交多个时间点的轨迹控制命令。

提供非阻塞高频轨迹执行接口。与set_joint_commands类似，但支持批量轨迹控制，适用于VLA推理批量输出等场景。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `trajectory` | [Trajectory](#trajectory-class) | 需要传参 | 包含关节命令路点的轨迹数据结构。必须指定 trajectory.joint_groups 或 trajectory.joint_names；如果两者都为空，则返回 INVALID_INPUT。每个 TrajectoryPoint 包含 time_from_start 和关节命令列表。关节命令包括位置（弧度）、速度（弧度/秒）、加速度（弧度/秒²）、作用力（牛·米）、Kp（位置增益）和 Kd（速度增益）。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示命令提交的成功或失败。立即返回，不等待执行完成（非阻塞）。 |

!!! warning
    每个 TrajectoryPoint.joint_command_vec 的顺序必须与 trajectory.joint_names 定义的关节顺序或 trajectory.joint_groups 的展开顺序一致。

### 设置关节位置 {#galbotrobot-set_joint_positions-function}

```python
def set_joint_positions(
    joint_positions: list[float],
    joint_groups: Sequence[str] = [],
    joint_names: Sequence[str] = [],
    is_blocking: bool = True,
    speed_rad_s: SupportsFloat = 0.2,
    timeout_s: SupportsFloat = 15.0
) -> ControlStatus
```

<small>按名称设置指定关节组的目标关节位置（用于低频关键帧/姿态转换） 命令机器人将指定关节移动到目标位置。

该运动以具有可配置速度限制的平滑轨迹执行。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `joint_positions` | list[float] | 需要传参 | 目标关节位置 |
| `joint_groups` | Sequence[str] | `[]` | 要控制的关节组名称。支持的组：腿部、头部、左臂、右臂。如果 joint_names 也为空，则不能为空，否则返回 INVALID_INPUT。 |
| `joint_names` | Sequence[str] | `[]` | 要控制的具体关节名称。此参数优先于 joint_groups。如果提供了 joint_names，则忽略 joint_groups。如果 joint_groups 也为空，则不能为空，否则返回 INVALID_INPUT。 |
| `is_blocking` | bool | `True` | 是否阻塞等待完成。true：阻塞直到完成或超时；false：发送后立即返回。 |
| `speed_rad_s` | SupportsFloat | `0.2` | 最大运动速度（弧度/秒） |
| `timeout_s` | SupportsFloat | `15.0` | 超时时间（秒）。|

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示运动命令的成功或失败 |

!!! warning
    此 API 不适合高频率的逐帧运动控制。

### 设置吸盘命令 {#galbotrobot-set_suction_cup_command-function}

```python
def set_suction_cup_command(end_effector: str, activate: bool) -> ControlStatus
```

<small>控制吸盘激活状态。

激活或停用指定的吸盘末端执行器。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `end_effector` | str | 需要传参 | 吸盘末端执行器 |
| `activate` | bool | 需要传参 | 是否激活吸盘 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示命令传输的成功或失败 |

### 设置音量 {#galbotrobot-set_volume-function}

```python
def set_volume(volume: SupportsFloat) -> bool
```

<small>设置系统全局音量值。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `volume` | SupportsFloat | 需要传参 | 音量值（0-100） |

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | 返回音量设置结果：成功为 `true`，失败为 `false`。 |

### 启动控制器 {#galbotrobot-start_controller-function}

```python
def start_controller(group_name: str = 'all') -> ControlStatus
```

<small>开始控制器执行。

激活控制器以开始发送命令。与 stop_controller 相反。需要事先获得硬件权限（获取）。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `group_name` | str | `'all'` | 要启动的控制器组名称 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示启动操作的成功或失败 |

### 启动麦克风流输入 {#galbotrobot-start_microphone_stream_input-function}

```python
def start_microphone_stream_input(
    callback: Callable,
    chunk_size: SupportsInt = 2560,
    use_raw_audio: bool = False
) -> str
```

<small>启动麦克风流音频输入。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `callback` | Callable | 需要传参 | 音频数据回调函数 |
| `chunk_size` | SupportsInt | `2560` | 每个音频块的样本数 |
| `use_raw_audio` | bool | `False` | 是否使用原始音频。<br>- false: 使用处理后的音频（默认）<br>- true: 输出原始 PCM 音频数据<br>（目前不支持动态配置） |

**返回值**

| 类型 | 描述 |
| --- | --- |
| str | str：用于标识音频输入流的流 ID。 |

### 停止音频流输出 {#galbotrobot-stop_audio_stream_output-function}

```python
def stop_audio_stream_output(stream_id: str = '') -> None
```

<small>停止指定音频输出流或所有活动音频输出流的播放。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `stream_id` | str | `''` | 输出流ID |

### 紧急停止底盘 {#galbotrobot-stop_base-function}

```python
def stop_base() -> ControlStatus
```

<small>紧急停止移动底座运动。

立即命令移动基地停止一切运动。这是一项安全功能，当需要立即停止基本运动时应使用。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示命令传输的成功或失败 |

### 停止控制器 {#galbotrobot-stop_controller-function}

```python
def stop_controller(group_name: str = 'all') -> ControlStatus
```

<small>停止控制器执行。

停止命令执行但保留硬件权限。与 start_controller 相反。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `group_name` | str | `'all'` | 要停止的控制器组名称 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示停止操作的成功或失败 |

### 停止麦克风流输入 {#galbotrobot-stop_microphone_stream_input-function}

```python
def stop_microphone_stream_input(stream_id: str = '') -> None
```

<small>停止指定的麦克风流式音频输入。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `stream_id` | str | `''` | 输出流ID |

### 停止轨迹执行 {#galbotrobot-stop_trajectory_execution-function}

```python
def stop_trajectory_execution() -> ControlStatus
```

<small>停止所有当前正在执行的关节轨迹。

立即停止执行所有关节组中的所有活动关节轨迹。停止后关节将保持当前位置。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示命令传输的成功或失败 |

### 切换控制器 {#galbotrobot-switch_controller-function}

```python
def switch_controller(controller_name: str) -> ControlStatus
```

<small>切换活动控制器策略。

将硬件控制切换到新的策略。请求会发送到 WBCS 控制器管理器，由其执行安全切换，并在接受请求后启动目标控制器。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `controller_name` | str | 需要传参 | 控制器名称字符串，例如 "chassis_pose_ctrl"。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [ControlStatus](#controlstatus-enum) | 控制状态，指示切换操作的成功或失败 |

### 等待关机 {#galbotrobot-wait_for_shutdown-function}

```python
def wait_for_shutdown() -> None
```

<small>阻塞直到关闭完成。

阻塞调用线程直到所有模块都正常关闭完毕。作为关闭序列的第二步调用，在 request_shutdown() 之后、destroy() 之前。</small>

!!! note
    当 is_running() 变为 false 时此函数将返回。

### 写入音频流输出 {#galbotrobot-write_audio_stream_output-function}

```python
def write_audio_stream_output(audio_chunk: str, stream_id: str = '') -> bool
```

<small>将PCM格式的音频数据块写入音频输出流以进行实时播放。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `audio_chunk` | str | 需要传参 | 音频数据块 |
| `stream_id` | str | `''` | 输出流ID |

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | 返回操作结果：音频写入并成功下发播放任务为 `true`，失败为 `false`。 |

### 全身与底盘归零 {#galbotrobot-zero_whole_body_and_base-function}

```python
def zero_whole_body_and_base(
    base_zero_pose: Pose,
    is_blocking: bool = True,
    leg_head_speed_rad_s: SupportsFloat = 0.2,
    leg_head_timeout_s: SupportsFloat = 15.0,
    params: Parameter = None
) -> tuple[MotionStatus, ControlStatus]
```

<small>一键归零：将全身关节回零，并将底盘位姿回到零位。

该接口会调用 `move_whole_body_joint_zero` 完成关节归零，并将底盘目标位姿设为零。若 `params` 为空指针，则使用 `default_param`。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `base_zero_pose` | [Pose](#pose-class) | 需要传参 | - |
| `is_blocking` | bool | `True` | - |
| `leg_head_speed_rad_s` | SupportsFloat | `0.2` | - |
| `leg_head_timeout_s` | SupportsFloat | `15.0` | - |
| `params` | [Parameter](#parameter-class) | `None` | - |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), [ControlStatus](#controlstatus-enum)] | - |

### 全身与底盘归零 {#galbotrobot-zero_whole_body_and_base-function}

```python
def zero_whole_body_and_base(
    frame_id: str = 'odom',
    reference_frame_id: str = 'odom',
    is_blocking: bool = True,
    leg_head_speed_rad_s: SupportsFloat = 0.2,
    leg_head_timeout_s: SupportsFloat = 15.0,
    params: Parameter = None
) -> tuple[MotionStatus, ControlStatus]
```

<small>一键归零：通过可选坐标系将全身关节归零，并将底座（x、y、航向角）归零。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `frame_id` | str | `'odom'` | 坐标系ID |
| `reference_frame_id` | str | `'odom'` | 参考坐标系ID |
| `is_blocking` | bool | `True` | 是否阻塞等待完成 |
| `leg_head_speed_rad_s` | SupportsFloat | `0.2` | 腿部和头部关节速度（弧度/秒） |
| `leg_head_timeout_s` | SupportsFloat | `15.0` | 腿部和头部运动超时（秒） |
| `params` | [Parameter](#parameter-class) | `None` | 额外参数 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), [ControlStatus](#controlstatus-enum)] | - |


---

<a id="module-galbotmotion"></a>

## 运动规划与执行 {#galbotmotion-class}

<small>Galbot 机器人的统一运动规划和控制接口。

该接口提供全面的机器人运动控制 API，包括： - 正向和逆向运动学计算 - 单链和多链轨迹规划 - 碰撞检测（自碰撞和环境） - 工具和障碍物管理 - 全身协调运动规划使用 GalbotMotion::get_instance(MachineType) 获取特定平台 (G1/S1) 的实例。所有角度单位为弧度，线性单位为米（SI 标准）。四元数必须归一化：√(x² + y² + z² + w²) = 1。</small>

### 添加障碍物 {#galbotmotion-add_obstacle-function}

```python
def add_obstacle(
    obstacle_id: str,
    obstacle_type: str,
    pose: list[float],
    scale: list[float] = [0.0, 0.0, 0.0],
    key: str = '',
    target_frame: str = 'world',
    ee_frame: str = 'ee_base',
    reference_joint_positions: list[float] = [],
    reference_base_pose: list[float] = [],
    ignore_collision_link_names: Sequence[str] = [],
    safe_margin: SupportsFloat = 0.0,
    resolution: SupportsFloat = 0.01
) -> MotionStatus
```

<small>将碰撞对象加载到环境中。

将几何或基于网格的障碍物插入环境中以避免碰撞。障碍可以是静态的（世界坐标系下固定的）或与机器人相关的。支持原始形状、网格、点云和深度图像。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `obstacle_id` | str | 需要传参 | 障碍物唯一标识符（场景中不得重复），后续可用于删除或更新。 |
| `obstacle_type` | str | 需要传参 | 障碍物几何类型 |
| `pose` | list[float] | 需要传参 | 障碍物位姿：[x, y, z, qx, qy, qz, qw]（米，四元数），相对于 target_frame。 |
| `scale` | list[float] | `[0.0, 0.0, 0.0]` | 几何尺寸（米）：<br>- box: [长度, 宽度, 高度]<br>- sphere: [半径, -, -]<br>- cylinder: [半径,高度,-]<br>- mesh/point_cloud: 缩放因子 |
| `key` | str | `''` | 类型特定数据：<br>- mesh/point_cloud: 文件路径（例如 "/path/to/model.stl"）<br>- depth_image: 相机源数据<br>- robot_state: 机器人状态数据 |
| `target_frame` | str | `'world'` | 位姿参考坐标系（默认 "world"），可为 "world"、"base_link" 或运动链名称（如 "left_arm"）。 |
| `ee_frame` | str | `'ee_base'` | 当 target_frame 为运动链名称时，指定链上参考帧（如 "ee_base"、"camera_base"、"camera_object"）。 |
| `reference_joint_positions` | list[float] | `[]` | 用于计算坐标变换的机器人关节状态（弧度）。为空时使用当前机器人状态。 |
| `reference_base_pose` | list[float] | `[]` | 地图坐标系下的机器人基座位姿：[x, y, z, qx, qy, qz, qw]。为空时使用当前定位。 |
| `ignore_collision_link_names` | Sequence[str] | `[]` | 忽略碰撞的连杆名称列表 |
| `safe_margin` | SupportsFloat | `0.0` | 安全距离缓冲（米）。当距离 < safe_margin 时判定碰撞，默认 0。 |
| `resolution` | SupportsFloat | `0.01` | 复杂几何体（mesh/point cloud/depth image）的离散化分辨率（米），默认 0.01。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [MotionStatus](#motionstatus-enum) | 运动状态：- 成功：障碍物添加成功 - 无效输入：无效的障碍物ID（重复）、类型或参数 - 故障：处理几何形状或添加到场景失败 |

!!! note
    点云说明：point_cloud 指通过此 API 显式加载的点云障碍物（通常来自文件/离线数据）。它与导航系统维护的点云地图不同，GalbotMotion 不会自动订阅或与 galbotNav 的点云地图同步碰撞检测。

!!! note
    障碍物会持续存在，直到显式删除或清空。

!!! note
    对于移动障碍物，请在新位姿处删除并重新添加（当前无更新方法）。

!!! warning
    较大的 safe_margin（安全边距）值可能会过度约束规划空间，导致无法找到可行解，请谨慎使用。

### 附加目标对象 {#galbotmotion-attach_target_object-function}

```python
def attach_target_object(
    obstacle_id: str,
    obstacle_type: str,
    pose: list[float],
    scale: list[float] = [0.0, 0.0, 0.0],
    key: str = '',
    target_frame: str = 'world',
    ee_frame: str = 'ee_base',
    reference_joint_positions: list[float] = [],
    reference_base_pose: list[float] = [],
    ignore_collision_link_names: Sequence[str] = [],
    safe_margin: SupportsFloat = 0.0,
    resolution: SupportsFloat = 0.01
) -> MotionStatus
```

<small>将碰撞物体附加到机器人上（例如，抓取的物体）。与 add_obstacle() 类似，但对象随机器人移动（连接到连杆/运动链），用于表示抓取的物体、传感器或有效载荷。

在运动过程中，对象相对于连接坐标系的姿态保持不变。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `obstacle_id` | str | 需要传参 | 要移除的障碍物ID |
| `obstacle_type` | str | 需要传参 | 障碍物几何类型 |
| `pose` | list[float] | 需要传参 | 物体位姿：[x, y, z, qx, qy, qz, qw]（米，四元数），在附着时相对于 target_frame。 |
| `scale` | list[float] | `[0.0, 0.0, 0.0]` | 几何尺寸（米）：box 为 [length, width, height]；sphere 为 [radius, -, -]；cylinder 为 [radius, height, -]。 |
| `key` | str | `''` | 障碍物唯一标识符 |
| `target_frame` | str | `'world'` | 附着参考坐标系（默认 "world"）；抓取物体场景通常填写运动链名称（如 "left_arm"）。 |
| `ee_frame` | str | `'ee_base'` | 当 target_frame 为运动链名称时，指定链上参考帧（如 "ee_base"、"camera_base" 等）。 |
| `reference_joint_positions` | list[float] | `[]` | 用于计算附着变换的机器人关节状态（弧度）。为空时使用当前机器人状态。 |
| `reference_base_pose` | list[float] | `[]` | 地图坐标系下的机器人基座位姿：[x, y, z, qx, qy, qz, qw]。为空时使用当前定位。 |
| `ignore_collision_link_names` | Sequence[str] | `[]` | 忽略碰撞的连杆名称列表 |
| `safe_margin` | SupportsFloat | `0.0` | 安全距离缓冲（米），默认 0。 |
| `resolution` | SupportsFloat | `0.01` | 复杂几何体的离散化分辨率（米），默认 0.01。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [MotionStatus](#motionstatus-enum) | 运动状态：SUCCESS（成功）、INVALID_INPUT（无效输入）或 FAULT（故障） |

!!! note
    点云说明：与 add_obstacle() 相同。此处的 point_cloud 是显式加载的点云对象，不会自动与任何导航端点云地图同步。

!!! note
    附加的对象随机器人移动；其碰撞几何体自动更新。

!!! note
    通常用于抓取和放置：抓取后附加目标对象，释放后分离。

!!! warning
    请确保 ignore_collision_link_names 包含抓取连杆，以避免误判为碰撞。

### 附加工具 {#galbotmotion-attach_tool-function}

```python
def attach_tool(chain: str, tool: str) -> MotionStatus
```

<small>将工具连接到末端执行器。

将工具（夹具、相机、定制末端执行器）加载到运动链上。更新运动学模型和碰撞几何体以包含该工具。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `chain` | str | 需要传参 | 用于挂载工具的运动链（例如 `left_arm`、`right_arm`）。 |
| `tool` | str | 需要传参 | 工具信息 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [MotionStatus](#motionstatus-enum) | 运动状态：- 成功：附加工具成功 - 无效输入：无效的运动链或工具名称 - 故障：附加工具失败 |

!!! note
    工具变换和碰撞几何体必须预先在机器人描述中配置。

!!! note
    附加新工具会自动分离该运动链上先前附加的任何工具。

!!! warning
    运动学和碰撞检查将反映附加的工具；请相应更新计划。

### 检查碰撞 {#galbotmotion-check_collision-function}

```python
def check_collision(
    start: Sequence[RobotStates],
    enable_collision_check: bool = True,
    params: Parameter = ...
) -> tuple[MotionStatus, list[bool]]
```

<small>检查机器人状态是否存在碰撞。

检查自身碰撞和与环境障碍物的碰撞，支持批量处理。因此，如果需要 Motion 考虑环境障碍物（包括点云），必须显式加载障碍物地图/对象（例如，obstacle_type = point_cloud 且在 key 中提供文件路径）。

注意：将实时感知集成到 galbotMotion 是未来计划，目前内部验证有限。

验证给定机器人配置是否无碰撞。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `start` | Sequence[[RobotStates](#robotstates-class)] | 需要传参 | 起始机器人状态 |
| `enable_collision_check` | bool | `True` | 是否启用碰撞检查 |
| `params` | [Parameter](#parameter-class) | `...` | 额外参数 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), list[bool]] | 元组（状态，碰撞结果）：<br>- 状态：检测完成时为 MotionStatus::SUCCESS，否则为错误码<br>- 碰撞结果：布尔向量（与 start 等长），true 表示检测到碰撞，false 表示无碰撞 |

!!! note
    用于验证计划轨迹或基于采样的规划器。

!!! note
    尊重先前添加的障碍物中的 safe_margin（安全边距）设置。

!!! note
    尊重先前添加的障碍物中的 safe_margin（安全边距）设置。

### 清空障碍物 {#galbotmotion-clear_obstacle-function}

```python
def clear_obstacle() -> MotionStatus
```

<small>从规划场景中移除所有碰撞障碍物。

清除整个障碍物集，将规划场景重置为空（机器人几何体除外）。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [MotionStatus](#motionstatus-enum) | - |

!!! note
    附加的对象（参见 attach_target_object）不会被清除。

!!! note
    即使场景已为空，也可以安全调用。

### 分离目标对象 {#galbotmotion-detach_target_object-function}

```python
def detach_target_object(obstacle_id: str) -> MotionStatus
```

<small>从机器人上分离物体（例如，释放后）。从机器人上移除附着的物体。通常在释放抓取的对象后调用。

该对象被完全从规划场景中移除（不转换为静态障碍物）。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `obstacle_id` | str | 需要传参 | - |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [MotionStatus](#motionstatus-enum) | - |

!!! note
    如需在移除后将对象作为静态障碍物保留在场景中，请使用 clear_obstacle()。

### 分离工具 {#galbotmotion-detach_tool-function}

```python
def detach_tool(chain: str) -> MotionStatus
```

<small>将当前工具与末端执行器分离。

相应地更新运动学模型和碰撞几何体。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `chain` | str | 需要传参 | 要分离工具的运动链 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [MotionStatus](#motionstatus-enum) | 运动状态：- 成功：分离工具成功 - 无效输入：无效的运动链名称或未附加工具 - 故障：分离工具失败 |

!!! note
    如果没有工具附加，则操作成功但无效果。

### 正向运动学 {#galbotmotion-forward_kinematics-function}

```python
def forward_kinematics(
    target_frame: str,
    reference_frame: str = 'base_link',
    joint_state: dict] = {},
    params: Parameter = ...
) -> tuple[MotionStatus, list[float]]
```

<small>计算目标连杆的正向运动学。

计算给定关节配置的指定连杆的笛卡尔姿态。对于确定末端执行器位置、验证配置或计算中间连杆姿态很有用。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `target_frame` | str | 需要传参 | 目标坐标系 |
| `reference_frame` | str | `'base_link'` | 参考坐标系 |
| `joint_state` | dict] | `{}` | 关节名到关节位置的映射；默认空字典表示使用当前机器人关节状态。 |
| `params` | [Parameter](#parameter-class) | `...` | 额外参数 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), list[float]] | 元组（状态，位姿向量）：<br>- 状态：成功时为 MotionStatus::SUCCESS，否则为错误码<br>- 位姿向量：[x, y, z, qx, qy, qz, qw]（米，四元数），失败时为空 |

!!! note
    关节角度以弧度为单位，输出位姿以米为单位的单位四元数表示。

!!! warning
    target_frame 必须是 URDF 模型中的有效连杆。

### 基于状态的正向运动学 {#galbotmotion-forward_kinematics_by_state-function}

```python
def forward_kinematics_by_state(
    target_frame: str,
    reference_robot_states: RobotStates = None,
    reference_frame: str = 'base_link',
    params: Parameter = ...
) -> tuple[MotionStatus, list[float]]
```

<small>使用完整的机器人状态计算正向运动学。

与 forward_kinematics() 类似，但接受 RobotStates 对象来指定完整的机器人配置（全身关节+底座姿态）。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `target_frame` | str | 需要传参 | 目标坐标系 |
| `reference_robot_states` | [RobotStates](#robotstates-class) | `None` | 参考机器人起始状态 |
| `reference_frame` | str | `'base_link'` | 参考坐标系 |
| `params` | [Parameter](#parameter-class) | `...` | 额外参数 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), list[float]] | 元组（状态，位姿向量）：<br>- 状态：成功时为 MotionStatus::SUCCESS，否则为错误码<br>- 位姿向量：[x, y, z, qx, qy, qz, qw]（米，四元数），失败时为空 |

!!! note
    在不修改实际状态的情况下为假设状态计算正向运动学时非常有用。

### 获取已构建障碍物列表 {#galbotmotion-get_built_obstacles_list-function}

```python
def get_built_obstacles_list() -> list[str]
```

<small>获取当前加载的障碍物 ID 列表。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[str] | - |

### 获取链关节状态 {#galbotmotion-get_chain_joint_state-function}

```python
def get_chain_joint_state() -> dict[str, list[float]]
```

<small>获取所有运动链的当前关节配置。

检索每条链的关节状态，将整体配置分解为各个链的贡献。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| dict[str, list[float]] | - |

!!! note
    关节向量大小因链的自由度而异。

### 获取末端执行器姿态 {#galbotmotion-get_end_effector_pose-function}

```python
def get_end_effector_pose(
    end_effector_frame: str,
    reference_frame: str = 'base_link'
) -> tuple[MotionStatus, list[float]]
```

<small>从机器人状态获取当前末端执行器姿态。

查询 TF（变换）树以检索指定末端执行器连杆的当前笛卡尔姿态。需要在机器人的 URDF 模型中定义该连杆。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `end_effector_frame` | str | 需要传参 | 末端执行器坐标系 |
| `reference_frame` | str | `'base_link'` | 参考坐标系 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), list[float]] | 元组 (状态, 位姿向量)：<br>- 状态：成功时为 MotionStatus::SUCCESS，错误码说明：<br>  - DATA_FETCH_FAILED: TF 查找失败<br>  - INVALID_INPUT: 无效的帧名称<br>- 位姿向量：[x, y, z, qx, qy, qz, qw]（单位：米，四元数），失败时为空 |

!!! note
    反映当前实际的机器人状态（非计划状态）。

!!! warning
    需要 TF 树正确发布且为最新状态。

### 获取指定链末端执行器姿态 {#galbotmotion-get_end_effector_pose_on_chain-function}

```python
def get_end_effector_pose_on_chain(
    chain_name: str,
    frame_id: str = 'EndEffector',
    reference_frame: str = 'base_link'
) -> tuple[MotionStatus, list[float]]
```

<small>获取特定运动链的当前末端执行器姿态。

通过链名称和坐标系类型检索末端执行器姿态的便捷方法，无需知道 URDF 中的确切连杆名称。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `chain_name` | str | 需要传参 | 链名称 |
| `frame_id` | str | `'EndEffector'` | 坐标系ID |
| `reference_frame` | str | `'base_link'` | 参考坐标系 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), list[float]] | 元组 (状态, 位姿向量)：状态（成功时为 MotionStatus::SUCCESS，否则为错误码），位姿向量 [x, y, z, qx, qy, qz, qw]（单位：米，四元数），失败时为空 |

!!! note
    内部将 chain_name + frame_id 映射到实际的 URDF 连杆名称。

### 获取雅可比矩阵 {#galbotmotion-get_jacobian-function}

```python
def get_jacobian(
    chain_name: str,
    target_frame: str = 'EndEffector',
    reference_frame: str = 'base_link',
    joint_state: dict] = {},
    params: Parameter = ...
) -> tuple[MotionStatus, list[list[float]]]
```

<small>计算指定运动链的雅可比矩阵</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `chain_name` | str | 需要传参 | 链名称 |
| `target_frame` | str | `'EndEffector'` | 计算雅可比的目标连杆："EndEffector"（法兰盘）或 "Tool"（工具中心点）。默认："EndEffector" |
| `reference_frame` | str | `'base_link'` | 参考坐标系："base_link"（机器人基座坐标系）或 "world"（世界坐标系）。默认："base_link" |
| `joint_state` | dict] | `{}` | 关节状态对象，包含当前关节位置 |
| `params` | [Parameter](#parameter-class) | `...` | 运动学参数配置 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), list[list[float]]] | 返回 numpy 数组，形状为 [6 x DOF]，表示末端执行器在参考坐标系下的雅可比矩阵 |

!!! note
    返回雅可比矩阵，形状为 [6 x DOF]，表示关节空间到任务空间的线性映射

!!! note
    用于运动学分析、力控、奇异值分解等场景

### 通过状态获取雅可比矩阵 {#galbotmotion-get_jacobian_by_state-function}

```python
def get_jacobian_by_state(
    chain_name: str,
    target_frame: str = 'EndEffector',
    reference_frame: str = 'base_link',
    reference_robot_states: RobotStates = None,
    params: Parameter = ...
) -> tuple[MotionStatus, list[list[float]]]
```

<small>通过给定的机器人状态计算指定运动链的雅可比矩阵</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `chain_name` | str | 需要传参 | 链名称 |
| `target_frame` | str | `'EndEffector'` | 计算雅可比的目标连杆。默认："EndEffector" |
| `reference_frame` | str | `'base_link'` | 参考坐标系。默认："base_link" |
| `reference_robot_states` | [RobotStates](#robotstates-class) | `None` | 机器人状态，包含关节位置信息 |
| `params` | [Parameter](#parameter-class) | `...` | 运动学参数配置 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), list[list[float]]] | 元组（状态，雅可比矩阵）：<br>- 状态：成功时为 MotionStatus::SUCCESS，否则为错误码<br>- 雅可比矩阵：6xN 矩阵（N 为链自由度），失败时为空 |

!!! note
    返回雅可比矩阵，形状为 [6 x DOF]

### 获取连杆名称 {#galbotmotion-get_link_names-function}

```python
def get_link_names(only_end_effector: bool = False) -> list[str]
```

<small>从运动学模型中获取机器人连杆名称。

检索机器人 URDF 模型中定义的连杆名称列表，可用于过滤末端执行器连杆或返回所有连杆。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `only_end_effector` | bool | `False` | 是否仅返回末端执行器连杆，true 仅返回末端执行器/工具连杆，false 返回所有连杆（包括底座、中间连杆等），默认 false（所有连杆） |

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[str] | 连杆名称字符串向量（如果检索失败则为空） |

!!! note
    基于连杆没有子连杆来检测末端执行器。

!!! note
    用于正向运动学查询或 TF 帧验证。

### 获取运动规划配置 {#galbotmotion-get_motion_plan_config-function}

```python
def get_motion_plan_config() -> tuple[MotionStatus, MotionPlanConfig]
```

<small>获取当前运动规划配置。

检索活动规划器配置，包括速度/加速度限制和规划算法参数。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), [MotionPlanConfig](#motionplanconfig-class)] | - |

!!! note
    用于检查当前限制或保存/恢复配置。

### 获取机器人状态 {#galbotmotion-get_robot_states-function}

```python
def get_robot_states() -> RobotStates
```

<small>获取当前完整的机器人状态。

检索当前全身关节配置和移动底座姿态。代表机器人的完整运动状态。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [RobotStates](#robotstates-class) | - |

!!! note
    反映实际机器人状态（来自传感器反馈/状态估计）。

!!! note
    用作规划操作的种子/参考。

### 获取支持的链 {#galbotmotion-get_supported_chains-function}

```python
def get_supported_chains() -> set[str]
```

<small>获取支持的运动链名称列表（例如 left_arm、right_arm）。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| set[str] | - |

### 获取支持的末端执行器坐标系 {#galbotmotion-get_supported_ee_frames-function}

```python
def get_supported_ee_frames() -> set[str]
```

<small>获取支持的末端执行器坐标系标识符集。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| set[str] | - |

### 获取支持的坐标系 {#galbotmotion-get_supported_frames-function}

```python
def get_supported_frames() -> set[str]
```

<small>获取支持的参考坐标系名称集。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| set[str] | - |

### 获取支持的连杆 {#galbotmotion-get_supported_links-function}

```python
def get_supported_links() -> set[str]
```

<small>获取支持的连杆名称列表（正向运动学/逆向运动学的 URDF 连杆名称）。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| set[str] | - |

### 获取支持的障碍物类型 {#galbotmotion-get_supported_obstacle_types-function}

```python
def get_supported_obstacle_types() -> set[str]
```

<small>获取支持的障碍物类型集（例如盒子、球体、圆柱体、网格）。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| set[str] | - |

### 获取支持的工具列表 {#galbotmotion-get_supported_tool_list-function}

```python
def get_supported_tool_list() -> set[str]
```

<small>获取 attach_tool 支持的工具名称列表。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| set[str] | - |

### 初始化 {#galbotmotion-init-function}

```python
def init() -> bool
```

<small>初始化运动规划系统和通信接口。

必须在任何其他 API 函数之前调用。初始化内部通信中间件，加载机器人运动学模型，并建立与控制服务的连接。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

!!! note
    可安全多次调用；成功后的后续调用返回第一次初始化的结果。

!!! warning
    如果 init() 返回 false，则所有其他 API 调用将失败。

### 逆向运动学 {#galbotmotion-inverse_kinematics-function}

```python
def inverse_kinematics(
    target_pose: list[float],
    chain_names: Sequence[str],
    target_frame: str = 'EndEffector',
    reference_frame: str = 'base_link',
    initial_joint_positions: dict] = {},
    enable_collision_check: bool = True,
    params: Parameter = ...
) -> tuple[MotionStatus, dict[str, list[float]]]
```

<small>计算目标笛卡尔姿态的逆运动学。

求解实现指定末端执行器姿态的关节配置。支持单链 IK（仅手臂）或协调多链 IK（手臂 + 躯干/腿）。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `target_pose` | list[float] | 需要传参 | 目标笛卡尔位姿：[x, y, z, qx, qy, qz, qw]（米，四元数）。 |
| `chain_names` | Sequence[str] | 需要传参 | 要解决逆运动学的运动链名称列表 |
| `target_frame` | str | `'EndEffector'` | 目标坐标系 |
| `reference_frame` | str | `'base_link'` | 参考坐标系 |
| `initial_joint_positions` | dict] | `{}` | 初始关节位置猜测 |
| `enable_collision_check` | bool | `True` | 是否启用碰撞检查 |
| `params` | [Parameter](#parameter-class) | `...` | 额外参数 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), dict[str, list[float]]] | 元组（状态，解映射）：<br>- 状态：若可求解则为 MotionStatus::SUCCESS，否则为错误码<br>- 解映射：{chain_name -> joint_angles}（弧度），失败时为空 |

!!! note
    IK 可能有多个解；返回第一个有效的解。

!!! note
    种子配置影响收敛速度和哪个解被选中。

!!! warning
    如果目标在工作空间之外或处于奇异配置，则无法保证有解。

### 基于状态的逆向运动学 {#galbotmotion-inverse_kinematics_by_state-function}

```python
def inverse_kinematics_by_state(
    target_pose: list[float],
    chain_names: Sequence[str],
    target_frame: str = 'EndEffector',
    reference_frame: str = 'base_link',
    reference_robot_states: RobotStates = None,
    enable_collision_check: bool = True,
    params: Parameter = ...
) -> tuple[MotionStatus, dict[str, list[float]]]
```

<small>使用完整的机器人状态作为种子计算逆运动学。

与 inverse_kinematics() 类似，但接受 RobotStates 来指定种子配置，从而允许精确控制整个机器人状态。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `target_pose` | list[float] | 需要传参 | 目标笛卡尔位姿：[x, y, z, qx, qy, qz, qw]（米，四元数）。 |
| `chain_names` | Sequence[str] | 需要传参 | 要解决逆运动学的运动链名称列表 |
| `target_frame` | str | `'EndEffector'` | 目标坐标系 |
| `reference_frame` | str | `'base_link'` | 参考坐标系 |
| `reference_robot_states` | [RobotStates](#robotstates-class) | `None` | 参考机器人起始状态 |
| `enable_collision_check` | bool | `True` | 是否启用碰撞检查 |
| `params` | [Parameter](#parameter-class) | `...` | 额外参数 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), dict[str, list[float]]] | 元组（状态，解映射）：<br>- 状态：若可求解则为 MotionStatus::SUCCESS，否则为错误码<br>- 解映射：{chain_name -> joint_angles}（弧度），失败时为空 |

!!! note
    在不修改实际状态的情况下为假设状态离线规划时非常有用。

### 轨迹规划 {#galbotmotion-motion_plan-function}

```python
def motion_plan(
    target: RobotStates,
    start: RobotStates = None,
    reference_robot_states: RobotStates = None,
    enable_collision_check: bool = True,
    params: Parameter = ...
) -> tuple[MotionStatus, dict[str, list[list[float]]]]
```

<small>规划单个运动链的轨迹。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `target` | [RobotStates](#robotstates-class) | 需要传参 | 目标位姿 |
| `start` | [RobotStates](#robotstates-class) | `None` | 起始机器人状态 |
| `reference_robot_states` | [RobotStates](#robotstates-class) | `None` | 参考机器人起始状态 |
| `enable_collision_check` | bool | `True` | 是否启用碰撞检查 |
| `params` | [Parameter](#parameter-class) | `...` | 额外参数 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), dict[str, list[list[float]]]] | 元组（状态，轨迹映射）：<br>- 状态：规划成功时为 MotionStatus::SUCCESS，否则为错误码<br>- 轨迹映射：{chain_name -> waypoint_list}，其中 waypoint_list 为关节配置序列（弧度） |

!!! note
    碰撞语义：GalbotMotion 不提供实时障碍物订阅；规划期间仅考虑通过 API 添加的障碍物。

!!! note
    轨迹时间参数化，具有速度/加速度约束。

!!! note
    对于直接执行（params->is_direct_execute=true），轨迹会自动下发到机器人执行。

!!! warning
    target 必须是 PoseState 或 JointStates；传递 base RobotStates 将导致 INVALID_INPUT 错误。

### 多路点轨迹规划 {#galbotmotion-motion_plan_multi_waypoints-function}

```python
def motion_plan_multi_waypoints(
    target: RobotStates,
    waypoint_poses: Sequence[list[float]],
    start: RobotStates = None,
    reference_robot_states: RobotStates = None,
    enable_collision_check: bool = True,
    params: Parameter = ...
) -> tuple[MotionStatus, dict[str, list[list[float]]]]
```

<small>通过多个链的路径点规划协调轨迹。

通过路径点序列实现协调的多臂或全身运动。每个链都可以有自己的路点序列，以同步方式执行。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `target` | [RobotStates](#robotstates-class) | 需要传参 | 目标位姿 |
| `waypoint_poses` | Sequence[list[float]] | 需要传参 | 路点位姿列表 |
| `start` | [RobotStates](#robotstates-class) | `None` | 起始机器人状态 |
| `reference_robot_states` | [RobotStates](#robotstates-class) | `None` | 参考机器人起始状态 |
| `enable_collision_check` | bool | `True` | 是否启用碰撞检查 |
| `params` | [Parameter](#parameter-class) | `...` | 额外参数 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), dict[str, list[list[float]]]] | 运动规划成功返回 `true`，失败返回 `false`。 |

!!! note
    所有链的轨迹在时间上同步以实现协调运动。

!!! note
    用于双臂操作或移动操作任务。

### 多路点轨迹规划 {#galbotmotion-motion_plan_multi_waypoints-function}

```python
def motion_plan_multi_waypoints(
    targets: dict]],
    start: Sequence[RobotStates] = [],
    reference_robot_states: RobotStates = None,
    enable_collision_check: bool = True,
    params: Parameter = ...
) -> tuple[MotionStatus, dict[str, list[list[float]]]]
```

<small>通过多个链的路径点规划协调轨迹。

通过路径点序列实现协调的多臂或全身运动。每个链都可以有自己的路点序列，以同步方式执行。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `targets` | dict]] | 需要传参 | 多路点目标位姿字典（每个运动链对应一个路点序列） |
| `start` | Sequence[[RobotStates](#robotstates-class)] | `[]` | 起始机器人状态 |
| `reference_robot_states` | [RobotStates](#robotstates-class) | `None` | 参考机器人起始状态 |
| `enable_collision_check` | bool | `True` | 是否启用碰撞检查 |
| `params` | [Parameter](#parameter-class) | `...` | 额外参数 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple[[MotionStatus](#motionstatus-enum), dict[str, list[list[float]]]] | 元组（状态，轨迹映射）：<br>- 状态：规划成功时为 MotionStatus::SUCCESS，否则为错误码<br>- 轨迹映射：{chain_name -> waypoint_list}（所有运动链） |

!!! note
    所有链的轨迹在时间上同步以实现协调运动。

!!! note
    用于双臂操作或移动操作任务。

### 移动全身关节到零位 {#galbotmotion-move_whole_body_joint_zero-function}

```python
def move_whole_body_joint_zero(
    is_blocking: bool = True,
    leg_head_speed_rad_s: SupportsFloat = 0.2,
    leg_head_timeout_s: SupportsFloat = 15.0,
    params: Parameter = ...
) -> MotionStatus
```

<small>将全身关节移动到预定义的零（家庭）配置。

腿部和头部关节通过 GalbotRobot（直接关节控制）进行控制，而左/右臂则通过启用碰撞检查的运动规划器进行规划。

零配置的联合顺序遵循 SDK 约定：leg(5) + head(2) + left_arm(7) + right_arm(7)。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `is_blocking` | bool | `True` | - |
| `leg_head_speed_rad_s` | SupportsFloat | `0.2` | - |
| `leg_head_timeout_s` | SupportsFloat | `15.0` | - |
| `params` | [Parameter](#parameter-class) | `...` | - |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [MotionStatus](#motionstatus-enum) | - |

### 移除障碍物 {#galbotmotion-remove_obstacle-function}

```python
def remove_obstacle(obstacle_id: str) -> MotionStatus
```

<small>从规划场景中移除碰撞障碍物。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `obstacle_id` | str | 需要传参 | - |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [MotionStatus](#motionstatus-enum) | - |

!!! note
    移除不存在的障碍物返回 INVALID_INPUT（非 NO_ERROR）。

### 设置末端执行器姿态 {#galbotmotion-set_end_effector_pose-function}

```python
def set_end_effector_pose(
    target_pose: list[float],
    end_effector_frame: str,
    reference_frame: str = 'base_link',
    reference_robot_states: RobotStates = None,
    enable_collision_check: bool = True,
    is_blocking: bool = True,
    timeout: SupportsFloat = -1.0,
    params: Parameter = ...
) -> MotionStatus
```

<small>命令末端执行器移动到目标笛卡尔坐标位姿。

笛卡尔运动命令的高级接口。内部执行逆运动学 (IK)、轨迹规划并执行运动。is_blocking 标志仅控制此 API 是等待完成还是在启动后台执行任务后立即返回。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `target_pose` | list[float] | 需要传参 | 目标笛卡尔位姿：[x, y, z, qx, qy, qz, qw]（米，四元数）。 |
| `end_effector_frame` | str | 需要传参 | 末端执行器坐标系 |
| `reference_frame` | str | `'base_link'` | 参考坐标系 |
| `reference_robot_states` | [RobotStates](#robotstates-class) | `None` | 参考机器人起始状态 |
| `enable_collision_check` | bool | `True` | 是否启用碰撞检查 |
| `is_blocking` | bool | `True` | 如果为真，则等待动作完成或超时。如果为假，机器人仍会执行动作，而此 API 会在启动一个等待执行完成的后台任务后立即返回。 |
| `timeout` | SupportsFloat | `-1.0` | SDK 等待动作完成的最长时间（以秒为单位）。如果小于 0，则使用 `params->timeout_second`。在非阻塞模式下，此超时时间应用于后台任务。 |
| `params` | [Parameter](#parameter-class) | `...` | 额外参数 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [MotionStatus](#motionstatus-enum) | 运动状态：- 成功：运动成功完成（阻塞）或后台执行开始（非阻塞）- 超时：运动超过超时时长- 输入无效：姿态或参数无效- 故障：规划或执行失败 |

!!! note
    运动类型（直线/关节空间）由 params->move_line 控制。

!!! note
    运动速度参数在 /data/galbot/config/default/service_motion_plan/traj_plan 下配置。

!!! note
    对于直接执行（params->is_direct_execute=true），避免传递 reference_robot_states。

!!! warning
    非阻塞模式不会取消或跳过机器人运动；它只会让此 API 立即返回。

### 设置运动规划配置 {#galbotmotion-set_motion_plan_config-function}

```python
def set_motion_plan_config(config: MotionPlanConfig) -> MotionStatus
```

<small>设置全局运动规划配置。

更新规划器设置，例如速度/加速度限制、规划算法参数和优化目标。影响后续所有的计划操作。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `config` | [MotionPlanConfig](#motionplanconfig-class) | 需要传参 | - |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [MotionStatus](#motionstatus-enum) | - |

!!! note
    更改会持续存在，直到显式重置或进程重启。

!!! note
    有关可用参数，请参阅 MotionPlanConfig 文档。

### 状态转字符串 {#galbotmotion-status_to_string-function}

```python
def status_to_string(status: MotionStatus) -> str
```

<small>将 MotionStatus 枚举转换为人类可读的字符串。

将状态代码映射到用于日志记录、错误报告或 UI 显示的描述性字符串。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `status` | [MotionStatus](#motionstatus-enum) | 需要传参 | - |

**返回值**

| 类型 | 描述 |
| --- | --- |
| str | - |

!!! note
    使用 status_string_map_ 进行查找；如果状态未知则返回 UNKNOWN。
---

<a id="module-galbotnavigation"></a>

## 移动导航 {#galbotnavigation-class}

<small>移动机器人底盘导航与定位接口。

该类提供线程安全的单例接口，用于控制移动底盘导航系统。支持二维位姿估计、重定位、带动态避障的目标导航与路径规划。导航系统在全局地图坐标系下工作，支持阻塞与非阻塞两种导航模式，并兼容差分驱动和全向底盘。除非另有说明，所有位姿参数均以地图坐标系表示。</small>

### 添加导航箱子 {#galbotnavigation-add_bounding_box-function}

```python
def add_bounding_box(box_info: dict) -> tuple
```

<small>添加用于导航障碍物过滤的箱子。

将 SDK 定义的箱子区域发送给融合服务，使导航在处理融合障碍物点时忽略这些区域，而不是把它们当作障碍物。box_tag 是箱子的唯一标记；后续调用 remove_bounding_box() 移除该箱子时，应传入相同的 box_tag。箱子位姿相对于 parent_link_name 表示。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `box_info` | dict | 需要传参 | 箱子信息参数，字段包括：<br>- box_size: [length_x, length_y, length_z]，箱子在局部 x/y/z 轴方向上的尺寸，单位为米。<br>- box_pose: [x, y, z, qx, qy, qz, qw]，箱子相对于 parent_link_name 的位姿。<br>- box_tag: 箱子的唯一标记，后续 remove_bounding_box() 需要使用相同的 box_tag。<br>- parent_link_name: box_pose 所在的父连杆或父坐标系名称。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 操作结果：成功时返回 SUCCESS；输入格式错误时返回 INVALID_INPUT；融合服务请求失败时返回 COMM_ERR。 |

### 挂载箱子到连杆 {#galbotnavigation-attach_box_to_link-function}

```python
def attach_box_to_link(box_info: dict, ignore_collision_links: Sequence[str] = []) -> tuple
```

<small>将箱子碰撞物挂载到机器人连杆。

该接口会把箱子作为附着碰撞物发送给 PNS。box_tag 是箱子的唯一标记；后续调用 detach_box_from_link() 解除该箱子挂载时，应传入相同的 box_tag。box_info.parent_link_name 作为 box_info.box_pose 的父连杆。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `box_info` | dict | 需要传参 | 箱子信息参数，字段包括：<br>- box_size: [length_x, length_y, length_z]，箱子在局部 x/y/z 轴方向上的尺寸，单位为米。<br>- box_pose: [x, y, z, qx, qy, qz, qw]，箱子相对于 parent_link_name 的位姿。<br>- box_tag: 箱子的唯一标记，后续 detach_box_from_link() 需要使用相同的 box_tag。<br>- parent_link_name: box_pose 所在的父连杆或父坐标系名称。 |
| `ignore_collision_links` | Sequence[str] | `[]` | 碰撞检测时需要忽略该附着箱子的机器人连杆列表。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 操作结果：成功时返回 SUCCESS；输入格式错误时返回 INVALID_INPUT；PNS 服务未就绪时返回 WAIT_INITIALIZED；PNS 请求失败时返回 COMM_ERR。 |

### 检查目标到达 {#galbotnavigation-check_goal_arrival-function}

```python
def check_goal_arrival() -> bool
```

<small>检查机器人是否成功达到当前目标。

该方法查询导航系统以确定机器人是否已在可接受的位置和方向公差内到达目标位姿。当使用非阻塞导航模式轮询完成情况时，这特别有用。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | 若机器人在容差阈值内到达目标则返回 `true`；若仍在导航、无活动目标或尚未到达则返回 `false`。 |

!!! note
    在非阻塞导航场景中最有用。

!!! note
    到达的公差阈值由导航模块的内部参数定义（通常在 YAML 配置文件中设置）。

!!! note
    如果没有激活的导航命令，此方法返回 false。

### 检查路径可达性 {#galbotnavigation-check_path_reachability-function}

```python
def check_path_reachability(goal_pose: numpy.ArrayLike, start_pose: numpy.ArrayLike) -> bool
```

<small>检查地图中是否存在从起点到目标的无碰撞路径。

此方法查询全局路径规划器以确定指定的起始姿态和目标姿态之间是否存在有效的无碰撞路径。这对于在尝试导航之前验证目标姿态或多目标路径规划非常有用。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `goal_pose` | numpy.ArrayLike | 需要传参 | 目标位姿（地图坐标系） |
| `start_pose` | numpy.ArrayLike | 需要传参 | 起始位姿 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | 若起点到目标存在无碰撞路径则返回 `true`；若未找到有效路径则返回 `false`。 |

!!! note
    此方法仅基于地图检查静态障碍物。

!!! note
    路径计算可能根据距离需要一些时间。

!!! note
    返回 true 并不保证成功导航。

### 从连杆解除箱子 {#galbotnavigation-detach_box_from_link-function}

```python
def detach_box_from_link(box_tag: SupportsInt) -> tuple
```

<small>从机器人连杆解除箱子碰撞物。

根据 box_tag 解除对应箱子的附着碰撞物。这里的 box_tag 应与 attach_box_to_link() 挂载该箱子时使用的 box_tag 保持一致。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `box_tag` | SupportsInt | 需要传参 | 箱子的唯一标记，应与 attach_box_to_link() 挂载该箱子时使用的 box_tag 一致。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 操作结果：成功时返回 SUCCESS；PNS 服务未就绪时返回 WAIT_INITIALIZED；PNS 请求失败时返回 COMM_ERR。 |

### 转储导航动态配置以进行调试 {#galbotnavigation-dump_navigation_configs-function}

```python
def dump_navigation_configs() -> tuple
```

<small>转储导航动态配置以进行调试。

此方法查询常用的导航配置键，并通过 SDK 日志记录器打印响应。它用于诊断和调试。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 导航状态指示所有调试查询请求是否已被接受。 |

!!! note
    输出格式取决于 PNS 服务响应，可能是 JSON 或 protobuf 文本格式。

### 获取导航箱子 {#galbotnavigation-get_bounding_box-function}

```python
def get_bounding_box() -> list
```

<small>获取当前用于导航障碍物过滤的箱子。

查询融合服务，返回当前的箱子信息列表。box_tag 是箱子的唯一标记。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list | 当前箱子信息列表；通信失败或没有可用箱子时返回空列表。 |

### 获取当前姿态 {#galbotnavigation-get_current_pose-function}

```python
def get_current_pose() -> list[float]
```

<small>获取地图坐标系中机器人底盘的当前估计位姿。

该方法返回来自定位系统的最新姿态估计。位姿表示机器人的 base_link 坐标系相对于地图坐标系原点的位置和方向。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[float] | 结构包含以下字段：- x: X坐标（米，地图坐标系） - y: Y坐标（米，地图坐标系） - theta: 方向（弧度，地图坐标系，逆时针从 x 轴算起） |

!!! note
    仅当 is_localized() 返回 true 时返回的位姿才有效。

!!! note
    该位姿表示机器人底盘接地轮廓（base footprint）的中心。

### 获取任务状态 {#galbotnavigation-get_navigation_status-function}

```python
def get_navigation_status() -> NavigationTaskStatus
```

<small>获取当前导航任务状态。

该接口适合在非阻塞模式下轮询任务进度，并根据状态判断任务是否完成。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [NavigationTaskStatus](#navigationtaskstatus-enum) | NavigationTaskStatus：当前任务状态。若尚未收到状态，则为 UNKNOWN；任务执行中为 RUNNING；任务结束后返回终态。 |

!!! note
    适用于非阻塞模式：循环查询 get_navigation_status()，并在终态或超时后退出。

### 查询任务状态 {#galbotnavigation-get_navigation_target_status-function}

```python
def get_navigation_target_status(task_id: str) -> NavigationTaskSnapshot
```

<small>查询异步导航任务的最新状态。

该接口用于获取已提交任务的当前执行结果，适合在非阻塞模式下持续监控任务进度。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `task_id` | str | 需要传参 | 任务标识，由对应异步导航接口返回。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [NavigationTaskSnapshot](#navigationtasksnapshot-class) | 请求对应任务的最新状态。 |

### 初始化 {#galbotnavigation-init-function}

```python
def init() -> bool
```

<small>初始化导航子系统及其依赖项。

在使用任何其他导航功能之前必须调用此方法。它初始化通信通道、加载地图、启动定位模块并准备路径规划器。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | 初始化成功返回 `true`，否则返回 `false`。 |

!!! note
    此方法应在获取单例实例后仅调用一次。

!!! note
    后续调用将返回第一次初始化的结果。

!!! warning
    在成功初始化前调用导航方法将导致错误。

### 检查是否已定位 {#galbotnavigation-is_localized-function}

```python
def is_localized() -> bool
```

<small>检查机器人当前是否在地图中定位。

该方法查询定位系统以确定机器人是否具有足够置信度的有效姿态估计。未定位的机器人不应执行导航任务。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | 若机器人已可靠定位则返回 `true`；若定位丢失或不确定则返回 `false`。 |

!!! note
    建议在发出导航命令前检查定位状态。

!!! note
    如果返回 false，请考虑调用 relocalize() 并提供初始猜测。

### 直线移动到目标 {#galbotnavigation-move_straight_to-function}

```python
def move_straight_to(
    goal_pose: numpy.ArrayLike,
    is_blocking: bool = True,
    timeout: SupportsFloat = 8
) -> tuple
```

<small>将机器人移动到里程计坐标系中的相对目标位姿。

此方法命令机器人移动到相对于其在里程计 (odom) 坐标系中的当前位置指定的姿态。这对于不需要基于地图的规划的短距离、精确的运动非常有用。与navigate_to_goal()不同，此方法不执行动态障碍物检测或全局路径规划。它使用全向运动规划来直接移动到目标。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `goal_pose` | numpy.ArrayLike | 需要传参 | 相对于当前机器人底座帧的目标位姿。<br>包含：<br>- x: 前后位移（米）<br>- y: 左右位移（米）<br>- theta: 转向角度（弧度） |
| `is_blocking` | bool | `True` | 执行模式标志。<br>- true (阻塞): 阻塞直到运动完成、失败或超时<br>- false (非阻塞): 发送导航命令后立即返回 |
| `timeout` | SupportsFloat | `8` | 阻塞模式最大等待时间（秒），默认 8.0 秒；仅在 is_blocking 为 true 时生效。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 导航状态指示结果：- 非阻塞模式：命令接受状态 - 阻塞模式：最终运动结果（成功、失败、超时） |

!!! note
    此方法不检查障碍物或碰撞。请先检查路径可达性。

!!! note
    此方法使用里程计帧，不需要地图帧。

!!! note
    适用于小的精确调整，如最终接近。

!!! warning
    由于禁用了碰撞检查，请确保路径无障。

!!! warning
    长距离下里程计漂移可能影响精度。建议缩短单次移动距离或定期重定位。

### 轨迹导航 {#galbotnavigation-navigate_along_trajectory-function}

```python
def navigate_along_trajectory(
    waypoints: Sequence[Pose],
    frame_id: str = 'map',
    speed_ratio: SupportsFloat = 1.0,
    enable_collision_check: bool = True
) -> TaskHandle
```

<small>使用有序三维位姿提交轨迹导航任务。

该接口将输入位姿视为轨迹参考，导航系统可以对路径进行平滑和优化，因此中间位姿不保证被精确经过，但最终位姿会作为导航目标。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `waypoints` | Sequence[[Pose](#pose-class)] | 需要传参 | 按顺序排列的轨迹位姿点。 |
| `frame_id` | str | `'map'` | 参考坐标系，支持 "map"、"base_link"。 |
| `speed_ratio` | SupportsFloat | `1.0` | 速度缩放因子 (0, 1.0]。 |
| `enable_collision_check` | bool | `True` | 是否启用碰撞检测。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [TaskHandle](#taskhandle-class) | 已提交任务的 task_id、请求结果和消息。 |

### 多路点导航 {#galbotnavigation-navigate_through_waypoints-function}

```python
def navigate_through_waypoints(
    waypoints: Sequence[Waypoint],
    frame_id: str = 'map',
    enable_collision_check: bool = True
) -> TaskHandle
```

<small>提交多路点导航任务。

该接口一次请求下发多个路点，并按照输入顺序逐点执行，适合需要明确经过多个目标位置的导航场景。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `waypoints` | Sequence[[Waypoint](#waypoint-class)] | 需要传参 | 按顺序排列的路点列表。 |
| `frame_id` | str | `'map'` | 参考坐标系，支持 "map"、"base_link"。 |
| `enable_collision_check` | bool | `True` | 是否启用碰撞检测。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [TaskHandle](#taskhandle-class) | 已提交任务的 task_id、请求结果和消息。 |

### 导航到目标 {#galbotnavigation-navigate_to_goal-function}

```python
def navigate_to_goal(
    goal_pose: numpy.ArrayLike,
    enable_collision_check: bool = True,
    is_blocking: bool = False,
    timeout: SupportsFloat = 8,
    omni_plan: bool = False
) -> tuple
```

<small>将机器人导航至地图坐标系中的目标位姿。

该方法命令移动底座使用全局路径规划器和局部轨迹控制器导航到指定的目标位姿。如果启用了碰撞检查，规划器将计算从当前姿态到目标的无碰撞路径，同时考虑静态地图障碍物和动态障碍物。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `goal_pose` | numpy.ArrayLike | 需要传参 | 目标位姿（地图坐标系） |
| `enable_collision_check` | bool | `True` | 是否启用碰撞检查 |
| `is_blocking` | bool | `False` | 执行模式标志。默认值：false。false（非阻塞）：发送导航命令后立即返回，并启动一个 SDK 端的监视线程。返回状态指示命令是否被接受，而不是是否已达到目标。true（阻塞）：阻塞，直到达到目标、导航失败或当前线程超时。返回状态反映最终的导航结果。 |
| `timeout` | SupportsFloat | `8` | SDK 端导航监控超时时间（以秒为单位）。默认值：8.0 秒。在阻塞模式下，当前线程监控此超时时间。在非阻塞模式下，后台监控线程使用此超时时间。如果在超时前未达到目标且导航尚未停止，SDK 将自动调用 `stop_navigation` 函数。 |
| `omni_plan` | bool | `False` | 运动规划模式标志。默认值：false。true：启用全向运动规划（全向驱动），允许机器人向任意方向移动并独立旋转。false：使用带运动学约束的差动驱动规划。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 导航状态指示结果：- 非阻塞模式：命令接受状态 - 阻塞模式：最终导航结果（成功、失败、超时） |

!!! note
    机器人必须先定位（is_localized() 返回 true），才能开始导航。

!!! note
    导航请求通信超时时间在内部是固定的，与 SDK 端导航监视器超时时间是分开的。

!!! note
    在阻塞模式和非阻塞模式下，SDK 端监控都会使用超时机制。

!!! warning
    长距离导航可能需要较长时间；建议使用非阻塞模式或监控进度。

### 导航到目标V2 {#galbotnavigation-navigate_to_goal_v2-function}

```python
def navigate_to_goal_v2(
    goal_pose: numpy.ArrayLike,
    max_vel: numpy.ArrayLike,
    pose_frame: str = 'map',
    enable_collision_check: bool = True,
    is_blocking: bool = False,
    timeout: SupportsFloat = 5.0,
    omni_plan: bool = False
) -> tuple
```

<small>使用导航 v2 接口引导机器人到达目标姿态。

此方法向 PNS 服务发送导航 v2 规划请求。它支持通过 pose_frame 设置全局和局部目标坐标系，并在发送目标请求之前应用导航速度和运行时超时配置。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `goal_pose` | numpy.ArrayLike | 需要传参 | 目标姿态：位置（x，y，z）以米为单位，方向以单位四元数（x，y，z，w）表示，在 pose_frame 中解释。 |
| `max_vel` | numpy.ArrayLike | 需要传参 | 最大导航速度限制 [vx, vy, vyaw]。每个参数必须在 [0.05, 1.5] 范围内。线速度分量单位为米/秒，偏航速度单位为弧度/秒。低于 0.05 的值可能太小，无法可靠地驱动基座。 |
| `pose_frame` | str | `'map'` | 目标姿态的参考系。仅“map”和“base_link”有效。默认值：“map”。“map”：地图坐标系中的全局目标姿态。“base_link”：相对于机器人基座的局部目标姿态。 |
| `enable_collision_check` | bool | `True` | 如果为真，则启用规划和运行时执行中最接近的 v2 碰撞检查字段。默认值：真。 |
| `is_blocking` | bool | `False` | 执行模式标志。默认值：false。false（非阻塞）：发送导航命令后立即返回，并启动一个 SDK 端的监视线程。返回状态指示命令是否被接受。true（阻塞）：阻塞，直到到达目标、导航失败、被中断或 SDK 端监视超时。返回状态反映最终的导航结果。 |
| `timeout` | SupportsFloat | `5.0` | 导航运行时超时时间（以秒为单位）。默认值：5.0 秒。此值通过 `set_navigation_timeout()` 函数发送到 PNS 服务。负值将禁用导航运动时间限制。当超时时间为非负数时，SDK 端监控使用超时时间 + 5.0 秒；对于负超时时间，SDK 端监控将等待直至收到终端任务状态报告。 |
| `omni_plan` | bool | `False` | 运动规划模式标志。默认值：false。true：启用全方位运动规划。false：使用基于航向的规划。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 导航状态指示结果：- 非阻塞模式下：命令接受状态 - 阻塞模式下：最终导航结果。成功和中断分别报告为 NavigationStatus::SUCCESS，失败报告为 NavigationStatus::FAIL，SDK 监视器超时报告为 NavigationStatus::TIMEOUT。 |

!!! note
    此方法使用导航 v2 主题和协议。

!!! note
    pose_frame 目前支持“map”表示全局目标，“base_link”表示局部目标。

!!! warning
    此方法可能会更改导航控制参数，进而影响基站控制行为，例如速度限制和导航超时。如果应用程序之后需要独立的底层基站控制，请重新设置基站控制参数以覆盖导航配置。

!!! warning
    长距离导航可能需要较长时间；建议使用非阻塞模式或监控进度。

### 速度指令导航机器人 {#galbotnavigation-navigate_with_velocity-function}

```python
def navigate_with_velocity(
    vx: SupportsFloat,
    vy: SupportsFloat,
    vyaw: SupportsFloat,
    duration_s: SupportsFloat = 3.0,
    enable_collision_check: bool = True
) -> tuple
```

<small>使用导航 v2 接口，通过速度指令导航机器人。

此方法发送基于速度的导航指令。该指令包含平面基座速度分量和持续时间；执行持续时间由导航服务处理。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `vx` | SupportsFloat | 需要传参 | 沿x轴的线速度，单位为米每秒。 |
| `vy` | SupportsFloat | 需要传参 | 沿y轴的线速度，单位为米每秒。 |
| `vyaw` | SupportsFloat | 需要传参 | 绕 z 轴的角速度，单位为弧度每秒。 |
| `duration_s` | SupportsFloat | `3.0` | 命令持续时间（秒）。必须大于 0.0。默认值：3.0 秒。 |
| `enable_collision_check` | bool | `True` | 如果为真，则启用运行时碰撞检查，通过最接近的匹配 v2 碰撞字段进行碰撞检测。默认值：真。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 导航状态指示导航服务是否已成功接受速度指令。 |

!!! note
    此方法使用导航 v2 主题和协议。

!!! note
    enable_collision_check 是一个运行时碰撞检查标志，而不是一个完整的避障策略开关。

!!! warning
    此方法是非阻塞的。它会在速度命令被接受后返回，而不是在速度持续时间结束后返回。

### 重定位 {#galbotnavigation-relocalize-function}

```python
def relocalize(init_pose: numpy.ArrayLike) -> tuple
```

<small>执行重新定位以重新估计机器人在地图坐标系中的姿态。

该方法重置定位滤波器并提供初始姿态估计，以帮助机器人在已知地图中重新建立其位置。当机器人失去定位或手动将机器人放置在已知位置时，这非常有用。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `init_pose` | numpy.ArrayLike | 需要传参 | 初始姿态估计 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 导航状态，指示重定位请求的结果。详见 NavigationStatus 枚举的取值说明。 |

!!! note
    重定位时机器人应保持静止以获得最佳效果。

!!! note
    调用此方法后，使用 is_localized() 验证成功。

### 移除导航箱子 {#galbotnavigation-remove_bounding_box-function}

```python
def remove_bounding_box(box_tag: SupportsInt) -> tuple
```

<small>移除用于导航障碍物过滤的箱子。

根据 box_tag 移除对应箱子。这里的 box_tag 应与 add_bounding_box() 添加该箱子时使用的 box_tag 保持一致。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `box_tag` | SupportsInt | 需要传参 | 箱子的唯一标记，应与 add_bounding_box() 添加该箱子时使用的 box_tag 一致。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 操作结果：成功时返回 SUCCESS；融合服务请求失败时返回 COMM_ERR。 |

### 设置导航到达阈值 {#galbotnavigation-set_navigation_arrival_threshold-function}

```python
def set_navigation_arrival_threshold(threshold: numpy.ArrayLike) -> tuple
```

<small>设置导航到达阈值。

此方法更新导航规划和控制使用的位置和偏航容差，以确定是否已到达目标。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `threshold` | numpy.ArrayLike | 需要传参 | 到达阈值 [x_error, y_error, yaw_error]。每个元素必须在 [0.03, 2.0] 范围内。位置误差以米为单位，偏航误差以弧度为单位。支持的最小精度为 0.03 米或弧度。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 导航状态，指示配置请求是否已被接受。 |

!!! note
    不同类型的任务可能需要不同的到达精度。请在开始相应的导航任务之前配置此值。

### 设置导航运动学限制 {#galbotnavigation-set_navigation_kinematics_limits-function}

```python
def set_navigation_kinematics_limits(
    vel_limit: numpy.ArrayLike,
    acc_limit: numpy.ArrayLike,
    jerk_limit: numpy.ArrayLike
) -> tuple
```

<small>设置导航运动学限制。

此方法通过 PNS 动态配置界面更新导航速度、加速度和加加速度限制。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `vel_limit` | numpy.ArrayLike | 需要传参 | 最大速度限制 [vx, vy, vyaw]。每个分量必须在 [0.05, 1.5] 范围内。线速度分量单位为米/秒，偏航速度单位为弧度/秒。低于 0.05 的值可能太小，无法可靠地驱动基座。 |
| `acc_limit` | numpy.ArrayLike | 需要传参 | 最大加速度限制 [ax, ay, ayaw]。每个分量的值必须在 [0.05, 7.5] 范围内。线加速度分量的单位为米/秒²，偏航加速度的单位为弧度/秒²。低于 0.05 的值可能太小，无法可靠地驱动底座。 |
| `jerk_limit` | numpy.ArrayLike | 需要传参 | 最大加加速度限制 [jx, jy, jyaw]。每个元素必须在 [0.05, 37.5] 范围内。线性加加速度分量单位为米/秒³，偏航加加速度单位为弧度/秒³。低于 0.05 的值可能太小，无法可靠地驱动基座。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 导航状态，指示配置请求是否已被接受。 |

!!! note
    此配置需要在开始导航任务之前设置。

!!! warning
    此方法可能会更改导航控制参数，进而影响基础控制行为。如果应用程序之后需要独立的底层基础控制，请重新设置基础控制参数以覆盖导航配置。

### 设置动态目标 {#galbotnavigation-set_navigation_target-function}

```python
def set_navigation_target(
    target: Pose,
    frame: str = 'map',
    speed_ratio: SupportsFloat = 1.0,
    enable_collision_check: bool = True
) -> TaskHandle
```

<small>异步提交动态导航目标。

该接口适用于目标可能频繁变化的场景，例如动态跟踪或遥操作。提交新目标后，导航系统会以最新目标为准重新规划；

前一个目标可能被后续请求抢占。为保证导航过程稳定，建议不要以过高频率调用。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `target` | [Pose](#pose-class) | 需要传参 | 目标位姿，格式为 Pose（x, y, z, qx, qy, qz, qw）。 |
| `frame` | str | `'map'` | 目标位姿参考坐标系，支持 "map"、"base_link"。 |
| `speed_ratio` | SupportsFloat | `1.0` | 速度缩放因子 (0, 1.0]。 |
| `enable_collision_check` | bool | `True` | 是否启用碰撞检测。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [TaskHandle](#taskhandle-class) | 已提交任务的 task_id、请求结果和消息。 |

### 设置导航超时时间 {#galbotnavigation-set_navigation_timeout-function}

```python
def set_navigation_timeout(timeout_s: SupportsFloat) -> tuple
```

<small>设置导航超时配置。

此方法通过 PNS 动态配置接口更新导航超时。它可作为不应无限期运行的任务的安全保障。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `timeout_s` | SupportsFloat | 需要传参 | 超时时间（秒）。|

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 导航状态，指示配置请求是否已被接受。 |

!!! note
    该超时的具体服务端含义由 PNS 导航服务定义。

### 设置导航速度限制 {#galbotnavigation-set_navigation_velocity_limit-function}

```python
def set_navigation_velocity_limit(vel_limit: numpy.ArrayLike) -> tuple
```

<small>设置导航速度限制。

此方法通过 PNS 动态配置接口更新导航速度限制。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `vel_limit` | numpy.ArrayLike | 需要传参 | 最大导航速度限制 [vx, vy, vyaw]。每个参数必须在 [0.05, 1.5] 范围内。线速度分量单位为米/秒，偏航速度单位为弧度/秒。低于 0.05 的值可能太小，无法可靠地驱动基座。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 导航状态，指示配置请求是否已被接受。 |

!!! note
    此配置需要在开始导航任务之前设置。

!!! warning
    此方法可能会更改导航控制参数，进而影响基础控制行为。如果应用程序之后需要独立的底层基础控制，请重新设置基础控制参数以覆盖导航配置。

### 停止导航 {#galbotnavigation-stop_navigation-function}

```python
def stop_navigation() -> tuple
```

<small>停止当前的导航任务并使机器人停止。

此方法立即取消任何正在进行的导航命令（来自navigate_to_goal()或move_straight_to()）并命令机器人停止。机器人将根据其运动学约束减速并安全停止。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 导航状态指示是否成功将停止命令发送到导航系统。 |

!!! note
    可在导航期间随时调用。

!!! note
    停止后，机器人的位置可能与原始位置不同。

!!! note
    机器人将尝试根据其加速度限制平滑停止。
---

<a id="module-galbotperception"></a>

## 感知模块接口 {#galbotperception-class}

<small>感知模块接口；通过get_instance(MachineType)获取单例实例。

G1平台专用：get_instance(MachineType::S1)会抛出std::runtime_error。</small>

### 获取模块的最新缓存结果 {#galbotperception-get_latest_result-function}

```python
def get_latest_result(module: PerceptionModule) -> tuple
```

<small>返回模块的最新缓存结果，不阻塞。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `module` | [PerceptionModule](#perceptionmodule-enum) | 需要传参 | 感知模块。|

**返回值**

| 类型 | 描述 |
| --- | --- |
| tuple | 如果有结果可用返回true，否则返回false。 |

### 初始化感知模块并加载模型 {#galbotperception-init-function}

```python
def init(enabled_modules: Set[PerceptionModule]) -> bool
```

<small>初始化感知模块并加载指定模块的模型。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `enabled_modules` | Set[[PerceptionModule](#perceptionmodule-enum)] | 需要传参 | 要启用的感知模块集合。|

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | 如果所有请求的模块都成功加载则返回true。 |

### 为指定模块运行一次推理 {#galbotperception-run_once-function}

```python
def run_once(module: PerceptionModule) -> bool
```

<small>为指定模块运行一次推理。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `module` | [PerceptionModule](#perceptionmodule-enum) | 需要传参 | 感知模块。|

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | 成功返回true，失败返回false。 |

!!! note
    初始化后，等待约10秒让模型准备就绪后再调用run_once。

### 等待模块产生新结果或超时 {#galbotperception-wait_for_new_result-function}

```python
def wait_for_new_result(module: PerceptionModule, timeout_s: SupportsFloat = 5.0) -> bool
```

<small>阻塞直到模块产生新结果或超时。与run_once配合使用获取最新输出。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `module` | [PerceptionModule](#perceptionmodule-enum) | 需要传参 | 感知模块。|
| `timeout_s` | SupportsFloat | `5.0` | 超时时间（秒）。|

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | 成功返回true，超时返回false。 |


---

<a id="module-types-enums"></a>

## 类型与枚举

### 音频数据结构 {#audiodata-class}

<small>音频数据结构。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `data` | list[int] | 音频数据包。 |
| `format` | str | 音频格式。 |
| `header` | [Header](#header-class) | 音频消息头。 |
| `type` | str | 音频类型。 |


---

### 碰撞检查选项 {#collisioncheckoption-class}

<small>碰撞检测启用/禁用配置。

该结构在运动规划和执行期间提供对碰撞检查的细粒度控制。它支持独立切换自碰撞检测（机器人连杆相互碰撞）和环境碰撞检测（机器人与障碍物或工作空间边界碰撞）。禁用碰撞检查可以提高计算性能，但可能会导致不安全的轨迹。在受控环境中谨慎使用。</small>

#### 检查环境碰撞检测是否禁用 {#collisioncheckoption-get_disable_env_collision_check-function}

```python
def get_disable_env_collision_check() -> bool
```

<small>检查环境碰撞检测是否禁用</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

#### 检查自碰撞检测是否禁用 {#collisioncheckoption-get_disable_self_collision_check-function}

```python
def get_disable_self_collision_check() -> bool
```

<small>检查自碰撞检测是否禁用</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

#### 打印碰撞检测配置到标准输出 {#collisioncheckoption-print-function}

```python
def print() -> None
```

<small>打印碰撞检测配置到标准输出</small>

#### 启用或禁用环境碰撞检测 {#collisioncheckoption-set_disable_env_collision_check-function}

```python
def set_disable_env_collision_check(disable: bool) -> None
```

<small>设置是否禁用环境碰撞检测</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `disable` | bool | 需要传参 | - |

!!! warning
    禁用环境检查可能导致与障碍物发生碰撞。

#### 启用或禁用自碰撞检测 {#collisioncheckoption-set_disable_self_collision_check-function}

```python
def set_disable_self_collision_check(disable: bool) -> None
```

<small>true禁用自碰撞检测，false启用</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `disable` | bool | 需要传参 | - |

!!! warning
    禁用自碰撞检查可能导致物理上不可行的配置。
---

### 控制状态 {#controlstatus-enum}

<small>控制命令执行状态枚举。

表示机器人控制命令的执行状态，包括关节控制、末端执行器控制等运动控制操作。</small>

| Enum Value | Description |
| --- | --- |
| `COMM_DISCONNECTED` | 通信断开 |
| `DATA_FETCH_FAILED` | 数据获取失败 |
| `FAULT` | 故障 |
| `INIT_FAILED` | 初始化失败 |
| `INVALID_INPUT` | 无效输入 |
| `IN_PROGRESS` | 进行中 |
| `PUBLISH_FAIL` | 发布失败 |
| `STOPPED_UNREACHED` | 已停止但未到达 |
| `SUCCESS` | 成功 |
| `TIMEOUT` | 超时 |


---

### 深度数据 {#depthdata-class}

<small>包含来自深度相机或 RGB-D 传感器的压缩深度图像数据。与 ROS 2 的 sensor_msgs/compressedImage 消息类型兼容（支持深度扩展）。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `data` | bytes | 包含原始或压缩深度图像数据的二进制数据块 |
| `depth_scale` | int | 深度缩放因子，用于将像素值转换为实际深度（米），真实深度 = 像素值 / depth_scale，例如：depth_scale = 1000 表示像素值单位为毫米 |
| `format` | str | 指定深度编码和压缩格式，例如："16UC1; compressedDepth png"（16 位无符号整数，PNG 压缩深度） |
| `header` | [Header](#header-class) | 包含采集时间戳和相机坐标系 |
| `height` | int | 深度图像的行数 |
| `width` | int | 深度图像的列数 |


---

### 检测与分割结果 {#detectionandsegmentationresult-class}

<small>单对象检测或实例分割结果（2D框、类别、可选掩码/关键点）。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `bbox` | tuple[int, int, int, int] | Bounding box as (x, y, width, height) |
| `class_index` | int | Class index |
| `class_name` | str | Class name |
| `confidence` | float | Confidence score |
| `keypoints` | list[tuple[float, float]] | Keypoints as list of (x, y) tuples |


---

### 检测结果 {#detectionresult-class}

<small>单个模块周期的聚合感知输出（图像、掩码、姿态、点云等）。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `bounding_boxes` | list[tuple[int, int, int, int]] | Bounding boxes as list of (x, y, width, height) |
| `class_indices` | list[int] | List of class indices |
| `class_names` | list[str] | List of class names |
| `confidences` | list[float] | List of confidences |
| `detection_results` | list[[DetectionAndSegmentationResult](#detectionandsegmentationresult-class)] | List of DetectionAndSegmentationResult |
| `grasp_pose_result` | list[list[float]] | Grasp pose results |
| `instance_mask` | Any | Instance mask as numpy array (HxW or HxWxC), or None if empty |
| `ocr_string` | list[str] | OCR results |
| `point_clouds` | list | Point clouds as list of Nx3 numpy arrays |
| `running_info` | str | Running info string |
| `sensor_name` | str | Sensor name |
| `target_point_poses` | list[numpy.NDArray[numpy.float32]"]] | 4x4 poses from perception proto field target_point_poses (same buffer as target_poses here) |
| `target_poses` | list[numpy.NDArray[numpy.float32]"]] | List of 4x4 target pose matrices (C++ targetPoses; perception proto target_point_poses fills this) |
| `timestamp_ns` | int | Timestamp in nanoseconds |

#### 清空结果 {#detectionresult-clear-function}

```python
def clear() -> None
```

<small>清空所有存储的结果。</small>

#### 获取结果信息 {#detectionresult-get_result_info-function}

```python
def get_result_info() -> str
```

<small>获取结果摘要字符串。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| str | - |


---

### 灵巧手状态 {#dexhandstate-class}

<small>包含带时间戳的关节反馈；并在可用时（例如 Sharpa）包含来自灵巧手力反馈话题的逐传感器力/力矩测量。Sharpa 每只手按 22 关节建模。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `force_sensor_map` | dict[str, [EffortInfo](#effortinfo-class)] | 命名力传感器映射（Sharpa；其他为空） |
| `joint_state` | [JointStateMessage](#jointstatemessage-class) | 灵巧手关节状态消息 |
| `timestamp_ns` | int | 状态时间戳（自纪元以来的纳秒数） |


---

### 灵巧手类型 {#dexhandtype-enum}

<small>SDK 使用此枚举将灵巧手命令和状态查询路由到正确的实现。Inspire 和 BrainCo 灵巧手共享标准关节命令/状态路径。Sharpa 灵巧手使用专用的 22 关节话题接口；完整状态在 DexhandState 中返回（包括力传感器）。</small>

| Enum Value | Description |
| --- | --- |
| `BRAINCO` | BrainCo 灵巧手 |
| `INSPIRE` | Inspire 灵巧手 |
| `SHARPA` | Sharpa 灵巧手 |


---

### 力矩信息 {#effortinfo-class}

<small>表示通常由力/扭矩传感器测量的 6 自由度 (6-DOF) 力螺旋（力和扭矩）。也称为空间力或广义力。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `force` | [Vector3](#vector3-class) | 力向量（牛顿）：[fx, fy, fz]<br>- fx: X 方向力<br>- fy: Y 方向力<br>- fz: Z 方向力 |
| `timestamp_ns` | int | 测量时间戳（自纪元以来的纳秒数） |
| `torque` | [Vector3](#vector3-class) | 力矩向量（牛顿·米）：[tx, ty, tz]<br>- tx: 绕 X 轴力矩<br>- ty: 绕 Y 轴力矩<br>- tz: 绕 Z 轴力矩 |


---

### 错误 {#error-class}

<small>描述单个模块或组件的错误，包括错误代码和用于调试和诊断的人类可读描述。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `commpent` | str | 组件 |
| `description` | str | 错误描述 |
| `error_code` | int | 用于程序化错误处理的数值错误代码 |


---

### 错误信息 {#errorinfo-class}

<small>包含来自多个模块或组件的带时间戳的错误消息集合。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `error_vec` | list[[Error](#error-class)] | 误差向量 |
| `timestamp_ns` | int | 收集错误的时间戳（自纪元以来的纳秒数） |


---

### 力数据 {#forcedata-class}

<small>包含来自 6 轴力/扭矩传感器的带有时间戳的力和扭矩测量值，通常安装在机器人手腕或工具端接口处。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `force` | [Vector3](#vector3-class) | 力 |
| `timestamp_ns` | int | 测量时间戳（自纪元以来的纳秒数） |
| `torque` | [Vector3](#vector3-class) | 力矩向量（牛顿·米）：[tx, ty, tz] |


---

### 坐标系 {#frametriad-class}

<small>表示坐标系三个正交轴的可视化表示，通常用于显示坐标系的方向和姿态。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `body_frame_id` | str | Body frame id |
| `header` | [Header](#header-class) | Message header |
| `pose` | [Pose](#pose-class) | None | Optional pose command |
| `reference_frame_id` | str | Reference frame id |
| `twist` | [Twist](#twist-class) | None | Optional twist command |
| `wrench` | [Wrench](#wrench-class) | None | Optional wrench command |


---

### G1控制器名称 {#g1controllername-enum}

<small>G1 控制器名称的字符串常量。

定义G1机器人型号支持的控制器名称。</small>

| Enum Value | Description |
| --- | --- |
| `CHASSIS_POSE_CTRL` | 底盘姿态控制器 |
| `CHASSIS_TWIST_CTRL` | 底盘速度控制器 |
| `CONTROLLER_NAME_NUM` | 控制器名称数量 |
| `HEAD_PVT_BYPASS_CTRL` | 头部位置-速度-力矩旁路控制器 |
| `HEAD_PVT_CTRL` | 头部位置-速度-力矩控制器 |
| `LEFT_ARM_PVT_BYPASS_CTRL` | 左臂位置-速度-力矩旁路控制器 |
| `LEFT_ARM_PVT_CTRL` | 左臂位置-速度-力矩控制器 |
| `LEFT_DEXHAND_CTRL` | 左手灵巧手控制器 |
| `LEFT_GRIPPER_CTRL` | 左夹爪控制器 |
| `LEG_PVT_BYPASS_CTRL` | 腿部位置-速度-力矩旁路控制器 |
| `LEG_PVT_CTRL` | 腿部位置-速度-力矩控制器 |
| `RIGHT_ARM_PVT_BYPASS_CTRL` | 右臂位置-速度-力矩旁路控制器 |
| `RIGHT_ARM_PVT_CTRL` | 右臂位置-速度-力矩控制器 |
| `RIGHT_DEXHAND_CTRL` | 右手灵巧手控制器 |
| `RIGHT_GRIPPER_CTRL` | 右夹爪控制器 |


---

### G1关节组 {#g1jointgroup-enum}

<small>"关节组"是 SDK 的主要控制/规划单元，而非单个关节： - **运动一致控制**：每个链/末端执行器组都会验证和执行命令 - **确定性命令排序**：joint_groups 按组顺序扩展为具体的 joint_names - **组级行为**：每个组都有自己的主动/被动属性和执行容忍度 **推荐用法**：在填充 API 参数（例如 joint_groups）时，使用此结构体中的常量。如果需要精确的关节名称，请在运行时通过 get_joint_names(true, {group_name}) 查询，而非硬编码。在同时接受 joint_groups 和 joint_names 的 API 中，joint_names 优先。</small>

| Enum Value | Description |
| --- | --- |
| `chassis` | 底盘机构组（关节位置控制中为被动），默认关节：chassis_joint1 ... chassis_joint4，典型用途：底盘状态分组；底座运动应使用底座 API |
| `head` | 头部 2 自由度链条，默认关节：head_joint1、head_joint2，典型用途：注视/相机朝向控制 |
| `left_arm` | 左臂 7 自由度链条，默认关节：left_arm_joint1 ... left_arm_joint7，典型用途：左臂 Reach/操作 |
| `left_dexhand` | 左手灵巧手组，默认关节：left_dexhand_joint1 ... left_dexhand_joint6，典型用途：多指灵巧操作（左） |
| `left_gripper` | 左夹爪链条，默认关节：left_gripper_joint1，典型用途：左夹爪开合和夹持宽度控制 |
| `left_suction_cup` | 左吸盘末端执行器组，默认关节：left_suction_cup_joint1，典型用途：左臂真空拾取/放置 |
| `leg` | 腿部链条，默认关节：leg_joint1 ... leg_joint5，典型用途：下半身姿态/运动相关控制 |
| `right_arm` | 右臂 7 自由度链条，默认关节：right_arm_joint1 ... right_arm_joint7，典型用途：右臂 Reach/操作 |
| `right_dexhand` | 右手灵巧手组，默认关节：right_dexhand_joint1 ... right_dexhand_joint6，典型用途：多指灵巧操作（右） |
| `right_gripper` | 右夹爪链条，默认关节：right_gripper_joint1，典型用途：右夹爪开合和夹持宽度控制 |
| `right_suction_cup` | 右吸盘末端执行器组，默认关节：right_suction_cup_joint1，典型用途：右臂真空拾取/放置 |


---

### Galbot One Foxtrot 传感器类型 {#galbotonefoxtrotsensor-enum}

<small>描述机器人手腕力传感器的力传感器枚举。

识别安装在机器人腕关节处的力/扭矩传感器，用于力控制操作和接触检测。</small>

| Enum Value | Description |
| --- | --- |
| `LEFT_WRIST_FORCE` | 左腕力传感器 |
| `RIGHT_WRIST_FORCE` | 右腕力传感器 |


---

### 夹爪状态 {#gripperstate-class}

<small>表示平行爪夹具的当前状态，包括张开宽度、运动状态和抓取力。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `effort` | float | 力矩 |
| `is_moving` | bool | 运动标志（来自运动窗口），false 表示在配置的时间窗口内未检测到有效运动，true 表示检测到有效运动 |
| `joint_positions` | list[float] | 夹爪关节位置（弧度），通常0-0.04米 |
| `timestamp_ns` | int | 状态时间戳（自纪元以来的纳秒数） |
| `velocity` | float | 夹爪开合速度（米/秒）。 |
| `width` | float | 夹爪开口宽度（米），距离 |


---

### 关节组命令 {#groupcommand-class}

<small>用于控制一组关节的命令结构，包含多个关节的目标位置和参数。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `joint_commands` | list[[JointCommand](#jointcommand-class)] | Joint commands at this point |
| `time_from_start_s` | float | Time from trajectory start in seconds |


---

### 消息头 {#header-class}

<small>标准消息头包含时间戳和坐标系信息。时间戳以纳秒的形式存储（与其他传感器类型统一）。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `frame_id` | str | 标识数据所在的坐标系，例如："base_link"、"world"、"camera_optical_frame"、"lidar_link"、"map" |
| `timestamp_ns` | int | 数据采集的时间戳（自纪元以来的纳秒数），记录数据被捕获或生成的时间 |


---

### IK 求解器配置 {#iksolverconfig-class}

<small>逆运动学 (IK) 解算器配置参数。

该结构配置数值逆运动学解算器，用于计算实现所需末端执行器姿态的关节配置。它支持具有可配置种子策略、收敛容差、关节限制处理和超时参数的碰撞感知 IK。IK 求解是一种迭代数值优化过程，可以受益于多次随机初始化来找到可行的无碰撞解决方案。</small>

#### 获取关节限制安全裕度 {#iksolverconfig-get_col_aware_ik_joint_limit_bias-function}

```python
def get_col_aware_ik_joint_limit_bias() -> float
```

<small>获取碰撞感知逆运动学关节限制偏差。较大的偏差会使求解器更倾向于避开碰撞区域。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| float | - |

#### 获取碰撞感知IK 求解器超时 {#iksolverconfig-get_col_aware_ik_timeout-function}

```python
def get_col_aware_ik_timeout() -> float
```

<small>获取碰撞感知逆运动学求解超时时间（秒）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| float | - |

#### 检查是否启用碰撞检查日志 {#iksolverconfig-get_enable_collision_check_log-function}

```python
def get_enable_collision_check_log() -> bool
```

<small>获取是否启用碰撞检测日志输出</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

#### 获取方向误差容差 {#iksolverconfig-get_rotation_eps-function}

```python
def get_rotation_eps() -> list[float]
```

<small>获取旋转收敛容差（弧度）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[float] | - |

#### 获取IK 求解器种子生成策略 {#iksolverconfig-get_seed_type-function}

```python
def get_seed_type() -> SeedType
```

<small>获取逆运动学求解种子类型</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [SeedType](#seedtype-enum) | - |

#### 获取笛卡尔位置误差容差 {#iksolverconfig-get_translation_eps-function}

```python
def get_translation_eps() -> list[float]
```

<small>获取平移收敛容差（米）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[float] | - |

#### 打印IK 求解器配置到标准输出 {#iksolverconfig-print-function}

```python
def print() -> None
```

<small>打印逆运动学求解器配置到标准输出</small>

#### 设置关节位置限制的安全裕度 {#iksolverconfig-set_col_aware_ik_joint_limit_bias-function}

```python
def set_col_aware_ik_joint_limit_bias(bias: SupportsFloat) -> None
```

<small>设置碰撞感知逆运动学关节限制偏差</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `bias` | SupportsFloat | 需要传参 | - |

!!! note
    防止 IK 求解器提议在奇点附近的配置。

#### 设置碰撞感知IK 求解器超时 {#iksolverconfig-set_col_aware_ik_timeout-function}

```python
def set_col_aware_ik_timeout(timeout: SupportsFloat) -> None
```

<small>设置碰撞感知逆运动学求解超时时间（秒）</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `timeout` | SupportsFloat | 需要传参 | - |

!!! note
    较长的超时允许更多种子尝试但会延迟规划。

#### 启用或禁用碰撞检测日志 {#iksolverconfig-set_enable_collision_check_log-function}

```python
def set_enable_collision_check_log(enable: bool) -> None
```

<small>设置是否启用碰撞检测日志输出</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `enable` | bool | 需要传参 | - |

!!! note
    用于调试由于碰撞约束导致的 IK 失败。

#### 设置方向误差容差 {#iksolverconfig-set_rotation_eps-function}

```python
def set_rotation_eps(eps: list[float]) -> None
```

<small>设置旋转收敛容差（弧度）</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `eps` | list[float] | 需要传参 | - |

!!! note
    当方向误差在此容差内时接受 IK 解。

#### 设置种子类型 {#iksolverconfig-set_seed_type-function}

```python
def set_seed_type(type: SeedType) -> None
```

<small>设置逆运动学求解种子类型</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `type` | [SeedType](#seedtype-enum) | 需要传参 | - |

#### 设置笛卡尔位置误差容差 {#iksolverconfig-set_translation_eps-function}

```python
def set_translation_eps(eps: list[float]) -> None
```

<small>设置平移收敛容差（米）</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `eps` | list[float] | 需要传参 | - |

!!! note
    当位置误差在此容差内时接受 IK 解。
---

### IMU数据 {#imudata-class}

<small>包含来自惯性测量单元 (IMU) 的带时间戳的数据，包括加速度计、陀螺仪和磁力计测量值。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `accel` | [Vector3](#vector3-class) | 线加速度（米/秒²）：[ax, ay, az]。 |
| `gyro` | [Vector3](#vector3-class) | 陀螺仪数据 |
| `magnet` | [Vector3](#vector3-class) | 磁力计数据 |
| `timestamp_ns` | int | 测量时间戳（自纪元以来的纳秒数） |


---

### 关节命令 {#jointcommand-class}

<small>指定轨迹或控制命令中单个机器人关节所需的运动参数。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `acceleration` | float | 加速度 |
| `effort` | float | 期望的关节力矩（牛顿·米） |
| `position` | float | 期望的关节位置（弧度） |
| `velocity` | float | 期望的关节速度（弧度/秒） |


---

### 单关节状态 {#jointstate-class}

<small>表示单个机器人关节的完整实时状态，包含关节标识、采样时间戳、运动学量（位置、速度、加速度）以及动力学量（力矩/effort 与电机电流）。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `acceleration` | float | - |
| `current` | float | - |
| `effort` | float | - |
| `position` | float | - |
| `timestamp_ns` | int | - |
| `velocity` | float | - |


---

### 关节状态消息 {#jointstatemessage-class}

<small>多个关节的关节状态的时间戳集合，通常表示机器人在某一时刻的完整关节配置的快照。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `joint_state_vec` | list[[JointState](#jointstate-class)] | 关节状态向量 |
| `timestamp_ns` | int | 采集时间戳（自纪元以来的纳秒数） |


---

### 关节状态 {#jointstates-class}

<small>表示运动链的目标关节配置。扩展 RobotStates 以指定基于关节的运动目标。用于关节轨迹规划和正向运动学计算。所有关节角度必须以弧度为单位。矢量大小必须与指定运动链的自由度匹配。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `joint_positions` | list[float] | - |

#### 获取类型 {#jointstates-get_type-function}

```python
def get_type() -> RobotStatesType
```

<small>获取状态类型，指示这是关节空间目标</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [RobotStatesType](#robotstatestype-enum) | - |

#### 设置关节 {#jointstates-set_joint-function}

```python
def set_joint(index: SupportsInt, val: SupportsInt) -> None
```

<small>设置指定索引的关节值</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `index` | SupportsInt | 需要传参 | - |
| `val` | SupportsInt | 需要传参 | - |

!!! note
    函数执行边界检查；无效索引被静默忽略。

!!! warning
    越界访问不会返回错误；请确保索引有效。

#### 设置关节位置 {#jointstates-set_joint_positions-function}

```python
def set_joint_positions(joints: list[float]) -> None
```

<small>设置所有关节位置</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `joints` | list[float] | 需要传参 | - |

!!! note
    向量大小应等于链中驱动关节的数量。
---

### 运动学边界 {#kinematicsboundary-class}

<small>机器人运动链关节的运动边界参数。

该结构定义了机器人运动链（例如，机械臂、移动底座或腿链）的运动学约束。它指定了链条中每个关节的位置、速度、加速度和加加速度限制。这些边界对于确保轨迹规划和执行过程中安全且物理上可行的运动至关重要。每个向量应包含运动链中每个关节的一个值。所有关节空间量均以弧度或每单位时间的弧度指定。</small>

#### 获取下限加速度限制 {#kinematicsboundary-get_acc_lower_limit-function}

```python
def get_acc_lower_limit() -> list[float]
```

<small>获取加速度下限（rad/s²）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[float] | - |

#### 获取上限加速度限制 {#kinematicsboundary-get_acc_upper_limit-function}

```python
def get_acc_upper_limit() -> list[float]
```

<small>获取加速度上限（rad/s²）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[float] | - |

#### 获取运动链名称 {#kinematicsboundary-get_chain_name-function}

```python
def get_chain_name() -> str
```

<small>获取该边界约束所属的运动链名称</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| str | - |

#### 获取下限加加速度限制 {#kinematicsboundary-get_jerk_lower_limit-function}

```python
def get_jerk_lower_limit() -> list[float]
```

<small>获取加加速度下限（rad/s³）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[float] | - |

#### 获取上限加加速度限制 {#kinematicsboundary-get_jerk_upper_limit-function}

```python
def get_jerk_upper_limit() -> list[float]
```

<small>获取加加速度上限（rad/s³）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[float] | - |

#### 获取下限位置限制 {#kinematicsboundary-get_lower_limit-function}

```python
def get_lower_limit() -> list[float]
```

<small>获取关节位置下限（rad）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[float] | - |

#### 获取上限位置限制 {#kinematicsboundary-get_upper_limit-function}

```python
def get_upper_limit() -> list[float]
```

<small>获取关节位置上限（rad）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[float] | - |

#### 获取下限速度限制 {#kinematicsboundary-get_vel_lower_limit-function}

```python
def get_vel_lower_limit() -> list[float]
```

<small>获取速度下限（rad/s）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[float] | - |

#### 获取上限速度限制 {#kinematicsboundary-get_vel_upper_limit-function}

```python
def get_vel_upper_limit() -> list[float]
```

<small>获取速度上限（rad/s）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[float] | - |

#### 打印输出 {#kinematicsboundary-print-function}

```python
def print() -> None
```

<small>打印运动学边界约束信息到标准输出</small>

#### 设置下限加速度限制 {#kinematicsboundary-set_acc_lower_limit-function}

```python
def set_acc_lower_limit(limits: list[float]) -> None
```

<small>设置加速度下限</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `limits` | list[float] | 需要传参 | - |

!!! note
    用于轨迹优化和平滑约束。

#### 设置上限加速度限制 {#kinematicsboundary-set_acc_upper_limit-function}

```python
def set_acc_upper_limit(limits: list[float]) -> None
```

<small>设置加速度上限</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `limits` | list[float] | 需要传参 | - |

!!! note
    用于轨迹优化和平滑约束。

#### 设置运动链名称 {#kinematicsboundary-set_chain_name-function}

```python
def set_chain_name(name: str) -> None
```

<small>设置该边界约束所属的运动链名称</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `name` | str | 需要传参 | - |

#### 设置下限加加速度限制 {#kinematicsboundary-set_jerk_lower_limit-function}

```python
def set_jerk_lower_limit(limits: list[float]) -> None
```

<small>设置加加速度下限</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `limits` | list[float] | 需要传参 | - |

!!! note
    加加速度约束可提高运动平滑度并减少机械应力。

#### 设置上限加加速度限制 {#kinematicsboundary-set_jerk_upper_limit-function}

```python
def set_jerk_upper_limit(limits: list[float]) -> None
```

<small>设置加加速度上限</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `limits` | list[float] | 需要传参 | - |

!!! note
    加加速度约束可提高运动平滑度并减少机械应力。

#### 设置下限位置限制 {#kinematicsboundary-set_lower_limit-function}

```python
def set_lower_limit(limits: list[float]) -> None
```

<small>设置关节位置下限</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `limits` | list[float] | 需要传参 | - |

!!! note
    向量大小必须等于链中的关节数。

#### 设置上限位置限制 {#kinematicsboundary-set_upper_limit-function}

```python
def set_upper_limit(limits: list[float]) -> None
```

<small>设置关节位置上限</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `limits` | list[float] | 需要传参 | - |

!!! note
    向量大小必须等于链中的关节数。

#### 设置下限速度限制 {#kinematicsboundary-set_vel_lower_limit-function}

```python
def set_vel_lower_limit(limits: list[float]) -> None
```

<small>设置速度下限</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `limits` | list[float] | 需要传参 | - |

!!! note
    双向关节通常为负值。

#### 设置上限速度限制 {#kinematicsboundary-set_vel_upper_limit-function}

```python
def set_vel_upper_limit(limits: list[float]) -> None
```

<small>设置速度上限</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `limits` | list[float] | 需要传参 | - |

!!! note
    双向关节通常为正值。
---

### 激光雷达数据 {#lidardata-class}

<small>与 ROS 2sensor_msgs/PointCloud2 兼容的通用 N 维点云结构。将点数据存储为二进制 blob，并使用定义数据布局的字段描述符。支持有序（结构化）和无序（非结构化）点云。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `data` | list[int] | 包含所有点数据的二进制数据块（按行优先顺序排列），大小应等于 row_step × height 字节，每个点占用 point_step 字节，布局根据 fields 描述符确定 |
| `fields` | list[[PointField](#pointfield-class)] | 描述每个点中存在的数据通道（x, y, z, intensity, rgb 等）及其二进制布局。 |
| `header` | [Header](#header-class) | 消息头 |
| `height` | int | 点云高度，无序点云 height = 1（单行），有序点云 height = 行数（例如，来自旋转 LiDAR 或深度相机） |
| `is_bigendian` | bool | 数据的字节序，true 表示大端序，false 表示小端序（x86/ARM 系统通常为小端序） |
| `is_dense` | bool | 是否所有点都有效，true 表示所有点都有效且没有 NaN 或 Inf 值，false 表示点云可能包含无效点（NaN 或 Inf） |
| `point_step` | int | 单个点结构的总字节大小，包括所有字段和填充，必须 >= 所有字段大小的总和，可能包含对齐填充 |
| `row_step` | int | 行行间距 |
| `width` | int | 点云宽度，无序点云 width = 点的总数，有序点云 width = 每行的点数（列数），总点数 = height × width |


---

### 直线轨迹碰撞检测基元 {#linetrajcheckprimitive-class}

<small>用于笛卡尔线性轨迹验证的几何基元配置。

该结构配置笛卡尔空间中线性末端执行器轨迹的碰撞检测几何表示。它支持两种基本类型：无限细线和扫掠体积圆柱体。选择适当的原语会影响碰撞检测的保守性和计算成本。圆柱体基元可以更准确地对机器人的实际扫描体积进行建模，但需要更昂贵的几何查询。</small>

#### 获取圆柱体基元半径 {#linetrajcheckprimitive-get_cylinder_prim_radius-function}

```python
def get_cylinder_prim_radius() -> float
```

<small>获取圆柱基元半径（米）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| float | - |

#### 获取直线检查基元类型 {#linetrajcheckprimitive-get_line_check_primitive_type-function}

```python
def get_line_check_primitive_type() -> PrimitiveType
```

<small>获取直线检查基元类型</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [PrimitiveType](#primitivetype-enum) | - |

#### 获取直线基元曲率 {#linetrajcheckprimitive-get_line_prim_curvature-function}

```python
def get_line_prim_curvature() -> float
```

<small>获取直线基元曲率</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| float | - |

#### 打印输出 {#linetrajcheckprimitive-print-function}

```python
def print() -> None
```

<small>打印直线轨迹检查基元信息到标准输出</small>

#### 设置圆柱体基元半径 {#linetrajcheckprimitive-set_cylinder_prim_radius-function}

```python
def set_cylinder_prim_radius(radius: SupportsFloat) -> None
```

<small>设置圆柱基元半径（米）</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `radius` | SupportsFloat | 需要传参 | - |

!!! note
    较大的半径增加安全裕度但可能过于保守。

!!! note
    仅当基元类型为 CYLINDER 时适用。

#### 设置直线检查基元类型 {#linetrajcheckprimitive-set_line_check_primitive_type-function}

```python
def set_line_check_primitive_type(type: PrimitiveType) -> None
```

<small>设置直线检查基元类型</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `type` | [PrimitiveType](#primitivetype-enum) | 需要传参 | - |

!!! note
    推荐 CYLINDER 用于安全关键应用。

#### 设置直线基元曲率 {#linetrajcheckprimitive-set_line_prim_curvature-function}

```python
def set_line_prim_curvature(curvature: SupportsFloat) -> None
```

<small>设置直线基元曲率</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `curvature` | SupportsFloat | 需要传参 | - |

!!! note
    控制如何将弯曲路径离散为直线段。

!!! note
    较低的值提高精度但增加计算成本。
---

### 日志级别 {#loglevel-enum}

<small>表示日志消息的严重级别。</small>

| Enum Value | Description |
| --- | --- |
| `CRITICAL` | 严重日志 |
| `DEBUG` | 调试日志 |
| `ERROR` | 错误日志 |
| `INFO` | 信息日志 |
| `TRACE` | 跟踪日志 |
| `WARN` | 警告日志 |


---

### 机器类型 {#machinetype-enum}

<small>此枚举定义了 Galbot SDK 支持的不同机器人平台或机器类型。客户端可以使用这些值来指定他们正在使用的机器人模型，特别是对于返回特定于平台的实现的工厂方法。将枚举保留在通用类型定义中可确保整个 SDK 的一致性，同时隐藏各个模块中的实现细节。</small>

| Enum Value | Description |
| --- | --- |
| `G1` | G1机器人 |
| `S1` | S1机器人 |


---

### 运动规划配置 {#motionplanconfig-class}

<small>全面的运动规划配置管理。

MotionPlanConfig 充当所有运动规划子系统的集中配置容器。它聚合了采样策略、轨迹生成参数、逆运动学解算器设置、碰撞检测选项、可行性验证标准和运动学约束边界。此类提供了用于配置复杂运动规划管道的统一接口，支持简单的机械臂规划和具有多个运动链的全身人形运动生成。配置对象通过共享指针进行延迟初始化和管理，以优化内存使用并支持可选功能配置。</small>

#### 创建碰撞检查选项 {#motionplanconfig-create_collision_check_option-function}

```python
def create_collision_check_option() -> CollisionCheckOption
```

<small>创建碰撞检测选项并返回</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [CollisionCheckOption](#collisioncheckoption-class) | - |

#### 创建IK 求解器配置 {#motionplanconfig-create_ik_solver_config-function}

```python
def create_ik_solver_config() -> IKSolverConfig
```

<small>创建逆运动学求解器配置并返回</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [IKSolverConfig](#iksolverconfig-class) | - |

#### 创建直线轨迹检查基元 {#motionplanconfig-create_line_traj_check_primitive-function}

```python
def create_line_traj_check_primitive() -> LineTrajCheckPrimitive
```

<small>创建直线轨迹检查基元并返回</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [LineTrajCheckPrimitive](#linetrajcheckprimitive-class) | - |

#### 创建采样器配置 {#motionplanconfig-create_sampler_config-function}

```python
def create_sampler_config() -> SamplerConfig
```

<small>创建采样器配置并返回</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [SamplerConfig](#samplerconfig-class) | - |

#### 创建轨迹可行性检查选项 {#motionplanconfig-create_trajectory_feasibility_check_option-function}

```python
def create_trajectory_feasibility_check_option() -> TrajectoryFeasibilityCheckOption
```

<small>创建轨迹可行性检查选项并返回</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [TrajectoryFeasibilityCheckOption](#trajectoryfeasibilitycheckoption-class) | - |

#### 创建轨迹规划配置 {#motionplanconfig-create_trajectory_plan_config-function}

```python
def create_trajectory_plan_config() -> TrajectoryPlanConfig
```

<small>创建轨迹规划配置并返回</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [TrajectoryPlanConfig](#trajectoryplanconfig-class) | - |

#### 获取碰撞检查选项 {#motionplanconfig-get_collision_check_option-function}

```python
def get_collision_check_option() -> CollisionCheckOption
```

<small>获取碰撞检测选项</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [CollisionCheckOption](#collisioncheckoption-class) | - |

!!! note
    使用 create_collision_check_option() 确保有效的配置。

#### 获取碰撞检查选项引用 {#motionplanconfig-get_collision_check_option_ref-function}

```python
def get_collision_check_option_ref() -> CollisionCheckOption
```

<small>获取碰撞检测选项引用</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [CollisionCheckOption](#collisioncheckoption-class) | - |

#### 获取可行性边界 {#motionplanconfig-get_feasibility_boundary-function}

```python
def get_feasibility_boundary() -> list[KinematicsBoundary]
```

<small>获取可行性边界约束</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[[KinematicsBoundary](#kinematicsboundary-class)] | - |

#### 获取硬关节约束 {#motionplanconfig-get_hard_joint_limit-function}

```python
def get_hard_joint_limit() -> list[KinematicsBoundary]
```

<small>获取硬关节位置限制边界</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[[KinematicsBoundary](#kinematicsboundary-class)] | - |

#### 获取IK 关节约束 {#motionplanconfig-get_ik_joint_limit-function}

```python
def get_ik_joint_limit() -> list[KinematicsBoundary]
```

<small>获取逆运动学关节位置限制边界</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[[KinematicsBoundary](#kinematicsboundary-class)] | - |

#### 获取IK 求解器配置 {#motionplanconfig-get_ik_solver_config-function}

```python
def get_ik_solver_config() -> IKSolverConfig
```

<small>获取逆运动学求解器配置</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [IKSolverConfig](#iksolverconfig-class) | - |

!!! note
    使用 create_ik_solver_config() 确保有效的配置。

#### 获取IK 求解器配置引用 {#motionplanconfig-get_ik_solver_config_ref-function}

```python
def get_ik_solver_config_ref() -> IKSolverConfig
```

<small>获取逆运动学求解器配置引用</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [IKSolverConfig](#iksolverconfig-class) | - |

#### 获取直线轨迹检查基元 {#motionplanconfig-get_line_traj_check_primitive-function}

```python
def get_line_traj_check_primitive() -> LineTrajCheckPrimitive
```

<small>获取直线轨迹检查基元</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [LineTrajCheckPrimitive](#linetrajcheckprimitive-class) | - |

!!! note
    使用 create_line_traj_check_primitive() 确保有效的配置。

#### 获取直线轨迹检查基元引用 {#motionplanconfig-get_line_traj_check_primitive_ref-function}

```python
def get_line_traj_check_primitive_ref() -> LineTrajCheckPrimitive
```

<small>获取直线轨迹检查基元引用</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [LineTrajCheckPrimitive](#linetrajcheckprimitive-class) | - |

#### 获取是否恢复 IK 关节限制 {#motionplanconfig-get_revert_ik_joint_limit-function}

```python
def get_revert_ik_joint_limit() -> bool
```

<small>获取是否恢复逆运动学关节限制</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

#### 获取需要恢复 IK 关节限制的运动链 {#motionplanconfig-get_revert_ik_joint_limit_chains-function}

```python
def get_revert_ik_joint_limit_chains() -> list[str]
```

<small>获取需要恢复逆运动学关节限制的运动链列表</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[str] | - |

#### 获取采样器配置 {#motionplanconfig-get_sampler_config-function}

```python
def get_sampler_config() -> SamplerConfig
```

<small>获取采样器配置</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [SamplerConfig](#samplerconfig-class) | - |

!!! note
    使用 create_sampler_config() 确保有效的配置。

#### 获取采样器配置引用 {#motionplanconfig-get_sampler_config_ref-function}

```python
def get_sampler_config_ref() -> SamplerConfig
```

<small>获取采样器配置引用</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [SamplerConfig](#samplerconfig-class) | - |

#### 获取采样关节约束 {#motionplanconfig-get_sampler_joint_limit-function}

```python
def get_sampler_joint_limit() -> list[KinematicsBoundary]
```

<small>获取采样器关节位置限制边界</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| list[[KinematicsBoundary](#kinematicsboundary-class)] | - |

#### 获取轨迹可行性检查选项 {#motionplanconfig-get_trajectory_feasibility_check_option-function}

```python
def get_trajectory_feasibility_check_option() -> TrajectoryFeasibilityCheckOption
```

<small>获取轨迹可行性检查选项</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [TrajectoryFeasibilityCheckOption](#trajectoryfeasibilitycheckoption-class) | - |

!!! note
    使用 create_trajectory_feasibility_check_option() 确保有效的配置。

#### 获取轨迹可行性检查选项引用 {#motionplanconfig-get_trajectory_feasibility_check_option_ref-function}

```python
def get_trajectory_feasibility_check_option_ref() -> TrajectoryFeasibilityCheckOption
```

<small>获取轨迹可行性检查选项引用</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [TrajectoryFeasibilityCheckOption](#trajectoryfeasibilitycheckoption-class) | - |

#### 获取轨迹规划配置 {#motionplanconfig-get_trajectory_plan_config-function}

```python
def get_trajectory_plan_config() -> TrajectoryPlanConfig
```

<small>获取轨迹规划配置</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [TrajectoryPlanConfig](#trajectoryplanconfig-class) | - |

!!! note
    使用 create_trajectory_plan_config() 确保有效的配置。

#### 获取轨迹规划配置引用 {#motionplanconfig-get_trajectory_plan_config_ref-function}

```python
def get_trajectory_plan_config_ref() -> TrajectoryPlanConfig
```

<small>获取轨迹规划配置引用</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [TrajectoryPlanConfig](#trajectoryplanconfig-class) | - |

#### 获取更新时间 {#motionplanconfig-get_update_time-function}

```python
def get_update_time() -> int
```

<small>获取更新时间参数</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| int | - |

#### 打印输出 {#motionplanconfig-print-function}

```python
def print() -> None
```

<small>将完整的运动规划配置打印到标准输出。

以人类可读格式输出所有子配置参数和运动学边界信息，便于调试、日志记录以及配置状态校验。</small>

#### 设置碰撞检查选项 {#motionplanconfig-set_collision_check_option-function}

```python
def set_collision_check_option(option: CollisionCheckOption) -> None
```

<small>设置碰撞检测选项</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `option` | [CollisionCheckOption](#collisioncheckoption-class) | 需要传参 | - |

#### 设置可行性边界 {#motionplanconfig-set_feasibility_boundary-function}

```python
def set_feasibility_boundary(boundary: Sequence[KinematicsBoundary]) -> None
```

<small>设置可行性边界约束</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `boundary` | Sequence[[KinematicsBoundary](#kinematicsboundary-class)] | 需要传参 | - |

!!! note
    这些边界用于一般轨迹可行性检查。

#### 设置硬关节约束 {#motionplanconfig-set_hard_joint_limit-function}

```python
def set_hard_joint_limit(boundary: Sequence[KinematicsBoundary]) -> None
```

<small>设置硬关节位置限制边界</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `boundary` | Sequence[[KinematicsBoundary](#kinematicsboundary-class)] | 需要传参 | - |

!!! note
    硬限制必须永不违反；通常对应于物理极限。

#### 设置IK 关节约束 {#motionplanconfig-set_ik_joint_limit-function}

```python
def set_ik_joint_limit(boundary: Sequence[KinematicsBoundary]) -> None
```

<small>设置逆运动学关节位置限制边界</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `boundary` | Sequence[[KinematicsBoundary](#kinematicsboundary-class)] | 需要传参 | - |

!!! note
    IK 限制可能比硬限制更紧以改善收敛性。

#### 设置IK 求解器配置 {#motionplanconfig-set_ik_solver_config-function}

```python
def set_ik_solver_config(config: IKSolverConfig) -> None
```

<small>设置逆运动学求解器配置</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `config` | [IKSolverConfig](#iksolverconfig-class) | 需要传参 | - |

#### 设置直线轨迹检查基元 {#motionplanconfig-set_line_traj_check_primitive-function}

```python
def set_line_traj_check_primitive(primitive: LineTrajCheckPrimitive) -> None
```

<small>设置直线轨迹检查基元</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `primitive` | [LineTrajCheckPrimitive](#linetrajcheckprimitive-class) | 需要传参 | - |

#### 设置是否恢复 IK 关节限制 {#motionplanconfig-set_revert_ik_joint_limit-function}

```python
def set_revert_ik_joint_limit(flag: bool) -> None
```

<small>设置是否恢复逆运动学关节限制</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `flag` | bool | 需要传参 | - |

!!! note
    用于通过暂时恢复极端限制来从受限配置中恢复。

#### 设置需要恢复 IK 关节限制的运动链 {#motionplanconfig-set_revert_ik_joint_limit_chains-function}

```python
def set_revert_ik_joint_limit_chains(chains: Sequence[str]) -> None
```

<small>设置需要恢复逆运动学关节限制的运动链列表</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `chains` | Sequence[str] | 需要传参 | - |

!!! note
    如果非空，自动启用 revert_ik_joint_limit 标志。

!!! note
    空向量禁用选择性恢复（适用于所有链）。

#### 设置采样器配置 {#motionplanconfig-set_sampler_config-function}

```python
def set_sampler_config(config: SamplerConfig) -> None
```

<small>设置采样器配置</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `config` | [SamplerConfig](#samplerconfig-class) | 需要传参 | - |

#### 设置采样关节约束 {#motionplanconfig-set_sampler_joint_limit-function}

```python
def set_sampler_joint_limit(boundary: Sequence[KinematicsBoundary]) -> None
```

<small>设置采样器关节位置限制边界</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `boundary` | Sequence[[KinematicsBoundary](#kinematicsboundary-class)] | 需要传参 | - |

!!! note
    采样限制定义了探索配置空间的有效范围。

#### 设置轨迹可行性检查选项 {#motionplanconfig-set_trajectory_feasibility_check_option-function}

```python
def set_trajectory_feasibility_check_option(option: TrajectoryFeasibilityCheckOption) -> None
```

<small>设置轨迹可行性检查选项</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `option` | [TrajectoryFeasibilityCheckOption](#trajectoryfeasibilitycheckoption-class) | 需要传参 | - |

#### 设置轨迹规划配置 {#motionplanconfig-set_trajectory_plan_config-function}

```python
def set_trajectory_plan_config(config: TrajectoryPlanConfig) -> None
```

<small>设置轨迹规划配置</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `config` | [TrajectoryPlanConfig](#trajectoryplanconfig-class) | 需要传参 | - |

#### 设置更新时间 {#motionplanconfig-set_update_time-function}

```python
def set_update_time(t: SupportsInt) -> None
```

<small>设置更新时间参数</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `t` | SupportsInt | 需要传参 | - |

!!! note
    用于配置版本控制和缓存失效。
---

### 运动状态 {#motionstatus-enum}

<small>机器人动作执行状态枚举。

表示机器人运动命令的执行状态，包括轨迹跟随、位姿到达等运动规划操作。</small>

| Enum Value | Description |
| --- | --- |
| `COMM_DISCONNECTED` | 通信断开 |
| `DATA_FETCH_FAILED` | 数据获取失败 |
| `FAULT` | 故障 |
| `INIT_FAILED` | 初始化失败 |
| `INVALID_INPUT` | 无效输入 |
| `IN_PROGRESS` | 进行中 |
| `PUBLISH_FAIL` | 发布失败 |
| `STATUS_NUM` | 状态数量 |
| `STOPPED_UNREACHED` | 已停止但未到达 |
| `SUCCESS` | 成功 |
| `TIMEOUT` | 超时 |
| `UNSUPPORTED_FUNCRION` | 不支持的函数 |


---

### 导航任务快照 {#navigationtasksnapshot-class}

<small>导航任务快照。</small>


---

### 导航任务状态 {#navigationtaskstatus-enum}

<small>导航任务状态。</small>

| Enum Value | Description |
| --- | --- |
| `CLOSE_TO_OBSTACLE` | 接近障碍物。 |
| `COLLISION` | 碰撞。 |
| `FAILED` | 失败。 |
| `INTERRUPTED` | 中断。 |
| `OCCUPIED` | 占用。 |
| `RUNNING` | 运行中。 |
| `SUCCESS` | 成功。 |
| `UNKNOWN` | 未知。 |


---

### 里程计数据 {#odomdata-class}

<small>里程计数据。 包含来自里程计源（轮式编码器、IMU 融合等）的机器人位姿和速度估计。用于机器人定位和导航。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `angular_velocity` | list[float] | 角速度 [ωx, ωy, ωz]（弧度/秒） |
| `linear_velocity` | list[float] | 线速度 [vx, vy, vz]（米/秒） |
| `orientation` | list[float] | 四元数方向 [qx, qy, qz, qw] |
| `position` | list[float] | 位置 [x, y, z]（米） |
| `timestamp_ns` | int | 里程计时间戳（自纪元以来的纳秒数） |


---

### 参数 {#parameter-class}

<small>运动规划参数配置类。

此类扩展了 PlannerConfig，为全身运动规划和执行提供全面的配置选项。它封装了执行模式、驱动类型、工具架处理、碰撞检查和坐标系规范。所有角度参数均以弧度为单位，线性参数以米（SI 单位）为单位。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `joint_state` | dict[str, list[float]] | - |
| `timeout_second` | float | - |

#### 获取驱动类型 {#parameter-get_actuate_type-function}

```python
def get_actuate_type() -> str
```

<small>获取驱动类型</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| str | - |

#### 获取是否阻塞 {#parameter-get_blocking-function}

```python
def get_blocking() -> bool
```

<small>获取是否阻塞执行</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

#### 获取是否检测碰撞 {#parameter-get_check_collision-function}

```python
def get_check_collision() -> bool
```

<small>获取是否进行碰撞检测</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

#### 获取是否直接执行 {#parameter-get_direct_execute-function}

```python
def get_direct_execute() -> bool
```

<small>获取是否直接执行</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

#### 获取参考帧 {#parameter-get_reference_frame-function}

```python
def get_reference_frame() -> str
```

<small>获取参考坐标系</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| str | - |

#### 获取超时 {#parameter-get_timeout-function}

```python
def get_timeout() -> float
```

<small>获取超时时间（秒）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| float | - |

#### 获取工具位姿 {#parameter-get_tool_pose-function}

```python
def get_tool_pose() -> bool
```

<small>获取目标工具位姿</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

#### 设置驱动类型 {#parameter-set_actuate-function}

```python
def set_actuate(actuate: str) -> None
```

<small>设置驱动类型</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `actuate` | str | 需要传参 | - |

!!! warning
    actuate 必须为受支持的取值（"with_chain_only"、"with_torso"、"with_leg"），否则行为未定义。

#### 设置是否阻塞 {#parameter-set_blocking-function}

```python
def set_blocking(blocking: bool) -> None
```

<small>设置是否阻塞执行</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `blocking` | bool | 需要传参 | - |

#### 设置是否检测碰撞 {#parameter-set_check_collision-function}

```python
def set_check_collision(check_collision: bool) -> None
```

<small>设置是否进行碰撞检测</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `check_collision` | bool | 需要传参 | - |

!!! warning
    禁用碰撞检查可能会导致不安全的轨迹。

#### 设置是否直接执行 {#parameter-set_direct_execute-function}

```python
def set_direct_execute(direct_execute: bool) -> None
```

<small>设置是否直接执行</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `direct_execute` | bool | 需要传参 | - |

#### 设置是否移动直线 {#parameter-set_move_line-function}

```python
def set_move_line(move_line: bool) -> None
```

<small>设置是否为直线运动</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `move_line` | bool | 需要传参 | - |

!!! note
    直线运动提供可预测的笛卡尔路径，但可能在狭窄空间中受限制。

#### 设置参考帧 {#parameter-set_reference_frame-function}

```python
def set_reference_frame(frame: str) -> None
```

<small>设置参考坐标系</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `frame` | str | 需要传参 | - |

!!! note
    必须是机器人 TF 树中的有效帧。

#### 设置超时 {#parameter-set_timeout-function}

```python
def set_timeout(timeout: SupportsFloat) -> None
```

<small>设置运动执行超时时间（秒）</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `timeout` | SupportsFloat | 需要传参 | - |

!!! note
    仅在阻塞模式启用时适用。

#### 设置工具位姿 {#parameter-set_tool_pose-function}

```python
def set_tool_pose(tool_pose: bool) -> None
```

<small>设置目标工具位姿</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `tool_pose` | bool | 需要传参 | - |


---

### 感知模块 {#perceptionmodule-enum}

<small>启用的感知管道（初始化时加载的模型集）。</small>

| Enum Value | Description |
| --- | --- |
| `FOUNDATION_STEREO` | 高精度立体深度；用于需要高精度的任务（如搬箱子场景）。 |
| `LIGHT_STEREO` | 轻量级立体深度；用于精度要求不高的场景（如迎宾场景）。此版本不支持。 |


---

### 点 {#point-class}

<small>表示三维笛卡尔空间中的位置。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `x` | float | - |
| `y` | float | - |
| `z` | float | - |


---

### 二维点 {#point2d-class}

<small>表示二维笛卡尔空间中的位置。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `x` | float | - |
| `y` | float | - |


---

### 点云字段 {#pointfield-class}

<small>描述 PointCloud2 点结构中的一个数据字段，定义其名称、类型、偏移量和计数。与 ROS 2sensor_msgs/PointField 兼容。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `count` | int | 此字段的数组长度，标量字段（x, y, z, intensity）通常为 1，数组字段可能大于 1（例如 count=3 表示 3 元素向量） |
| `datatype` | ... | 数据类型 |
| `offset` | int | 此字段相对于点数据结构起始位置的字节偏移量，例如：对于点布局 [x(float32), y(float32), z(float32), intensity(float32)]，x 的偏移为 0，y 的偏移为 4，z 的偏移为 8，intensity 的偏移为 12 |


---

### 点云字段数据类型 {#pointfielddatatype-enum}

<small>数据类型枚举。

定义点云字段的原始数据类型，确定每个字段值的字节大小和解释方法。</small>

| Enum Value | Description |
| --- | --- |
| `FLOAT32` | 32位浮点数 |
| `FLOAT64` | 64位浮点数 |
| `INT16` | 16位整数 |
| `INT32` | 32位整数 |
| `INT8` | 8位整数 |
| `UINT16` | 16位无符号整数 |
| `UINT32` | 32位无符号整数 |
| `UINT8` | 8位无符号整数 |
| `UNKNOWN` | 未知 |


---

### 姿态 {#pose-class}

<small>姿态（位置+方向）结构。

表示 3D 空间中的完整 6-DOF（自由度）姿态，结合位置（平移）和方向（旋转）信息。常用于机器人末端执行器姿态、物体姿态和坐标系变换。</small>


---

### 二维位姿 {#pose2d-class}

<small>二维位姿（位置+偏航）结构，适用于移动基座和导航目标表示二维笛卡尔空间中的平面位姿，结合了位置（平移）和航向角信息。

常用于移动基座位姿和局部导航目标。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `theta` | float | - |


---

### 姿态状态 {#posestate-class}

<small>表示笛卡尔空间 (SE(3)) 中的目标末端执行器姿态。扩展 RobotStates 为运动链指定基于姿态的运动目标。用于逆运动学和笛卡尔轨迹规划。姿态值：以米为单位的位置，以四元数为单位的方向。坐标系必须存在于机器人的 TF 树中。</small>

#### 获取类型 {#posestate-get_type-function}

```python
def get_type() -> RobotStatesType
```

<small>获取位姿状态类型</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [RobotStatesType](#robotstatestype-enum) | - |


---

### 几何基元类型 {#primitivetype-enum}

<small>原始类型相关说明。</small>

| Enum Value | Description |
| --- | --- |
| `CYLINDER` | 圆柱体 |
| `LINE` | 直线 |


---

### 四元数 {#quaternion-class}

<small>使用四元数表示 (x, y, z, w) 表示 3D 旋转。单位四元数的大小为 1，表示有效旋转。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `w` | float | - |
| `x` | float | - |
| `y` | float | - |
| `z` | float | - |


---

### RGB数据 {#rgbdata-class}

<small>包含来自 RGB 相机的压缩彩色图像数据。兼容 ROS 2sensor_msgs/CompressedImage 格式。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `data` | bytes | 包含压缩图像数据的二进制数据块 |
| `format` | str | 指定压缩格式和编码 |
| `header` | [Header](#header-class) | 包含采集时间戳和相机坐标系 |


---

### 机器人状态 {#robotstates-class}

<small>封装机器人的完整运动状态，包括全身关节配置和移动底座位姿。此类作为更专业的状态表示（PoseState、JointStates）的基础，并在整个规划和控制管道中用于状态规范和反馈。所有角度值均以弧度为单位，线性值以米（SI 单位）为单位。基本姿态使用四元数表示方向（x、y、z、qx、qy、qz、qw）。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `base_state` | list[float] | - |
| `whole_body_joint` | list[float] | - |

#### 获取类型 {#robotstates-get_type-function}

```python
def get_type() -> RobotStatesType
```

<small>获取机器人状态类型</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [RobotStatesType](#robotstatestype-enum) | - |

#### 设置基座状态 {#robotstates-set_base_state-function}

```python
def set_base_state(base_pose: Pose) -> None
```

<small>设置底座状态（位姿）</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `base_pose` | [Pose](#pose-class) | 需要传参 | - |

!!! note
    四元数必须单位归一化（x^2 + y^2 + z^2 + w^2 = 1）。

#### 设置全身关节 {#robotstates-set_whole_body_joint-function}

```python
def set_whole_body_joint(joint_positions: list[float]) -> None
```

<small>设置全身关节位置</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `joint_positions` | list[float] | 需要传参 | - |

!!! note
    向量大小应等于总驱动关节数。
---

### 机器人状态类型 {#robotstatestype-enum}

<small>用于区分派生状态类型的枚举。

用于RobotStates派生类的运行时类型识别。</small>

| Enum Value | Description |
| --- | --- |
| `JOINT` | 关节 |
| `POSE` | 姿态 |
| `ROBOT_STATES` | 机器人状态数量 |


---

### 采样器配置 {#samplerconfig-class}

<small>基于采样的运动规划器的配置参数。

该结构配置基于采样的规划算法（例如，RRT、RRT*）。它控制状态空间采样分辨率、插值设置、路径简化和规划终止条件。基于采样的规划器通过随机采样状态并将它们连接起来构建运动计划图来探索配置空间。</small>

#### 获取是否插值 {#samplerconfig-get_interpolate-function}

```python
def get_interpolate() -> bool
```

<small>获取是否启用插值</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

#### 获取插值数量 {#samplerconfig-get_interpolation_cnt-function}

```python
def get_interpolation_cnt() -> int
```

<small>获取插值点数量</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| int | - |

#### 获取最大规划时间 {#samplerconfig-get_max_planning_time-function}

```python
def get_max_planning_time() -> float
```

<small>获取最大规划时间（秒）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| float | - |

#### 获取最大简化时间 {#samplerconfig-get_max_simplification_time-function}

```python
def get_max_simplification_time() -> float
```

<small>获取最大简化时间（秒）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| float | - |

#### 获取是否简化 {#samplerconfig-get_simplify-function}

```python
def get_simplify() -> bool
```

<small>获取是否启用简化</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

#### 获取状态检查分辨率 {#samplerconfig-get_state_check_resolution-function}

```python
def get_state_check_resolution() -> float
```

<small>获取状态检查分辨率</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| float | - |

#### 获取状态检查类型 {#samplerconfig-get_state_check_type-function}

```python
def get_state_check_type() -> StateCheckType
```

<small>获取状态检查类型</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [StateCheckType](#statechecktype-enum) | - |

#### 获取终止条件类型 {#samplerconfig-get_termination_condition_type-function}

```python
def get_termination_condition_type() -> TerminationConditionType
```

<small>获取终止条件类型</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [TerminationConditionType](#terminationconditiontype-enum) | - |

#### 打印输出 {#samplerconfig-print-function}

```python
def print() -> None
```

<small>打印采样器配置信息到标准输出</small>

#### 设置是否插值 {#samplerconfig-set_interpolate-function}

```python
def set_interpolate(enable: bool) -> None
```

<small>设置是否启用插值</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `enable` | bool | 需要传参 | - |

!!! note
    插值可提高轨迹平滑度和碰撞检测覆盖率。

#### 设置插值数量 {#samplerconfig-set_interpolation_cnt-function}

```python
def set_interpolation_cnt(cnt: SupportsInt) -> None
```

<small>设置插值点数量</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `cnt` | SupportsInt | 需要传参 | - |

!!! note
    较高的计数可改善碰撞检测但增加计算成本。

#### 设置最大规划时间 {#samplerconfig-set_max_planning_time-function}

```python
def set_max_planning_time(time: SupportsFloat) -> None
```

<small>设置最大规划时间（秒）</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `time` | SupportsFloat | 需要传参 | - |

!!! note
    如果找到精确解，规划可能提前终止（取决于终止条件）。

#### 设置最大简化时间 {#samplerconfig-set_max_simplification_time-function}

```python
def set_max_simplification_time(time: SupportsFloat) -> None
```

<small>设置最大简化时间（秒）</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `time` | SupportsFloat | 需要传参 | - |

!!! note
    较长的简化时间可能产生更短、更平滑的路径。

#### 设置是否简化 {#samplerconfig-set_simplify-function}

```python
def set_simplify(enable: bool) -> None
```

<small>设置是否启用简化</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `enable` | bool | 需要传参 | - |

!!! note
    简化减少路点并提高轨迹效率。

#### 设置状态检查分辨率 {#samplerconfig-set_state_check_resolution-function}

```python
def set_state_check_resolution(resolution: SupportsFloat) -> None
```

<small>设置状态检查分辨率</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `resolution` | SupportsFloat | 需要传参 | - |

!!! note
    较低的值增加规划精度但可能减慢计算速度。

#### 设置状态检查类型 {#samplerconfig-set_state_check_type-function}

```python
def set_state_check_type(type: StateCheckType) -> None
```

<small>设置状态检查类型</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `type` | [StateCheckType](#statechecktype-enum) | 需要传参 | - |

#### 设置终止条件类型 {#samplerconfig-set_termination_condition_type-function}

```python
def set_termination_condition_type(type: TerminationConditionType) -> None
```

<small>设置终止条件类型</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `type` | [TerminationConditionType](#terminationconditiontype-enum) | 需要传参 | - |


---

### 随机种子类型 {#seedtype-enum}

<small>指定逆运动学 (IK) 解算器的初始化策略。不同的种子类型会影响收敛速度和解的质量。</small>

| Enum Value | Description |
| --- | --- |
| `RANDOM_PROGRESSIVE_SEED` | 随机渐进种子 |
| `RANDOM_SEED` | 随机种子 |
| `USER_DEFINED_SEED` | 用户自定义种子 |


---

### 传感器类型 {#sensortype-enum}

<small>描述机器人上各种传感器的传感器类型枚举。

识别机器人上可用于感知、定位和操作任务的不同传感器类型。</small>

| Enum Value | Description |
| --- | --- |
| `BASE_LIDAR` | 基座激光雷达 |
| `BASE_ULTRASONIC` | 基座超声波 |
| `CHASSIS_IMU` | 底盘IMU |
| `HEAD_LEFT_CAMERA` | 左眼相机 |
| `HEAD_RIGHT_CAMERA` | 右眼相机 |
| `LEFT_ARM_CAMERA` | 左臂相机 |
| `LEFT_ARM_DEPTH_CAMERA` | 左臂深度相机 |
| `LEFT_FRONT_SURROUND_CAMERA` | 左前方环视相机 |
| `LEFT_REAR_SURROUND_CAMERA` | 左后方环视相机 |
| `LIDAR_IMU` | 雷达IMU |
| `RIGHT_ARM_CAMERA` | 右臂相机 |
| `RIGHT_ARM_DEPTH_CAMERA` | 右臂深度相机 |
| `RIGHT_FRONT_SURROUND_CAMERA` | 右前方环视相机 |
| `RIGHT_REAR_SURROUND_CAMERA` | 右后方环视相机 |
| `TORSO_IMU` | 躯干IMU |


---

### SingoriX目标 {#singorixtarget-class}

<small>SingoriX控制器的目标表示，用于与SingoriX外部控制器通信。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `header` | [Header](#header-class) | Message header |
| `target_group_trajectory_map` | dict[str, [TargetGroupTrajectory](#targetgrouptrajectory-class)] | Joint-space trajectory map |
| `target_task_trajectory_map` | dict[str, [TargetTaskTrajectory](#targettasktrajectory-class)] | Task-space trajectory map |


---

### 状态检查类型 {#statechecktype-enum}

<small>状态检查类型相关说明。</small>

| Enum Value | Description |
| --- | --- |
| `EUCLIDEAN_DISTANCE` | 欧氏距离 |
| `RADIAN_DISTANCE` | 弧度距离 |


---

### 吸盘动作状态 {#suction_action_state-enum}

<small>代表真空吸盘末端执行器的运行状态，跟踪从空闲到成功或失败的抽吸过程。</small>

| Enum Value | Description |
| --- | --- |
| `FAILED` | 失败 |
| `IDLE` | 空闲 |
| `SUCCESS` | 吸盘动作成功 |
| `SUCKING` | 吸取中 |


---

### 吸盘状态 {#suctioncupstate-class}

<small>包含真空吸盘夹具的当前状态，包括激活状态、压力读数和动作状态。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `action_state` | [SUCTION_ACTION_STATE](#suction_action_state-enum) | 动作状态 |
| `activation` | bool | 激活 |
| `pressure` | float | 压力 |
| `timestamp_ns` | int | 状态时间戳（自纪元以来的纳秒数） |


---

### 同步观测数据 {#syncedobservation-class}

<small>同步多传感器观测数据。

包含按时间戳对齐的相机帧和可选关节状态。对齐锚点为传入 get_synced_observation() 的第一个相机。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `depth_data_map` | dict[[SensorType](#sensortype-enum), [DepthData](#depthdata-class)] | Timestamp-aligned depth frames |
| `joint_state` | [JointStateMessage](#jointstatemessage-class) | Nearest-neighbor joint sample for anchor timestamp (JointStateMessage \| None) |
| `rgb_data_map` | dict[[SensorType](#sensortype-enum), [RgbData](#rgbdata-class)] | Timestamp-aligned RGB frames |


---

### 目标配置 {#targetconfig-class}

<small>目标的配置参数，包含目标类型、采样方式、约束条件等设置。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `target_data` | int | Target data bitmask |
| `target_id` | str | Target identifier |
| `target_priority` | int | Target priority |
| `target_sampling` | [TargetSampling](#targetsampling-enum) | Sampling strategy |
| `target_ts` | [Timestamp](#timestamp-class) | Target timestamp |
| `target_type` | int | Target type bitmask |


---

### 目标关节组轨迹 {#targetgrouptrajectory-class}

<small>目标在关节组空间中的轨迹，包含一系列途经点和时间信息。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `group_commands` | list[[GroupCommand](#groupcommand-class)] | Trajectory points |
| `joint_names` | list[str] | Joint names |
| `target_config` | [TargetConfig](#targetconfig-class) | Target configuration |


---

### 目标采样 {#targetsampling-enum}

<small>目标轨迹的采样方法，用于在路径点之间生成中间点。</small>

| Enum Value | Description |
| --- | --- |
| `TARGET_SAMPLING_B_SPLINES` | B样条采样 |
| `TARGET_SAMPLING_CUBIC_SPLINES` | 三次样条采样 |
| `TARGET_SAMPLING_CUSTOM` | 自定义采样 |
| `TARGET_SAMPLING_DEFAULT` | 默认采样 |
| `TARGET_SAMPLING_DIRECT_PASS` | 直接传递 |
| `TARGET_SAMPLING_LINEAR_INTERPOLATE` | 线性插值采样 |
| `TARGET_SAMPLING_QUINTIC_SPLINES` | 五次样条采样 |
| `TARGET_SAMPLING_S_CURVE_PROFILE` | S曲线轮廓采样 |
| `TARGET_SAMPLING_TRAPEZOIDAL_PROFILE` | 梯形轮廓采样 |


---

### 目标任务轨迹 {#targettasktrajectory-class}

<small>目标在任务空间中的轨迹，包含任务级别的约束和要求。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `group_names` | list[str] | Related group names |
| `joint_names` | list[str] | Related joint names |
| `subtask_names` | list[str] | Subtask names |
| `target_config` | [TargetConfig](#targetconfig-class) | Target configuration |
| `task_commands` | list[[TaskCommand](#taskcommand-class)] | Trajectory points |


---

### 任务命令 {#taskcommand-class}

<small>任务级别的命令结构，包含一个或多个目标和执行参数。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `subtask_commands` | list[[FrameTriad](#frametriad-class)] | Subtask commands at this point |
| `time_from_start_s` | float | Time from trajectory start in seconds |


---

### 导航任务句柄 {#taskhandle-class}

<small>异步提交导航任务后返回的句柄。</small>


---

### 终止条件类型 {#terminationconditiontype-enum}

<small>终止条件类型相关说明。</small>

| Enum Value | Description |
| --- | --- |
| `TIMEOUT` | 仅当超过最大规划时间时终止 |
| `TIMEOUT_AND_EXACT_SOLUTION` | 超时或精确解 |


---

### 时间戳 {#timestamp-class}

<small>表示具有秒和纳秒分量的高精度时间点。兼容 ROS 2builtin_interfaces/Time 和 std_msgs/Header 时间戳格式。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `nanosec` | int | 纳秒 |
| `sec` | int | 秒 |


---

### 轨迹 {#trajectory-class}

<small>表示一个完整的机器人轨迹，包含多个随时间变化的路点。joint_groups 和 joint_names 不能同时为空。如果同时为空，函数将返回 [ControlStatus](#galbot-sdk-controlstatus-enum)::INVALID_INPUT。此限制确保了关节顺序的确定性，防止因隐式内部默认顺序（可能在 SDK 版本之间变化）导致的难以察觉的 bug。使用方法：推荐设置具有语义组名的 joint_groups 或 joint_names。如果同时设置，joint_names 优先于 joint_groups</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `joint_groups` | list[str] | 关节组名称列表，如 ["left_arm", "right_arm"]。注意：joint_groups 和 joint_names 不能同时为空 |
| `joint_names` | list[str] | 显式关节名称。当非空时，优先于 joint_groups，并且仅验证为活动关节。当 joint_groups 也为空时，不能同时为空。 |
| `points` | list[[TrajectoryPoint](#trajectorypoint-class)] | 有序的轨迹路点列表。每个点的 joint_command_vec 必须与 joint_names 或 joint_groups 定义的关节顺序匹配。关节顺序的确定方式：(1) 如果 joint_names 非空，则使用 joint_names；(2) 否则使用 joint_groups 按顺序展开（例如，{"head","left_arm"} 展开为 head_joint1, head_joint2, left_arm_joint1, ... left_arm_joint7）。 |


---

### 轨迹控制状态 {#trajectorycontrolstatus-enum}

<small>机器人轨迹执行状态枚举。

表示机器人沿着由多个路点组成的预先规划的轨迹运行时的实时执行状态。</small>

| Enum Value | Description |
| --- | --- |
| `COMPLETED` | 已完成 |
| `DATA_FETCH_FAILED` | 数据获取失败 |
| `ERROR` | 错误日志 |
| `INVALID_INPUT` | 无效输入 |
| `RUNNING` | 运行中 |
| `STOPPED_UNREACHED` | 轨迹执行过程中停止但未达到终点 |


---

### 轨迹可行性检查选项 {#trajectoryfeasibilitycheckoption-class}

<small>轨迹验证和可行性检查配置。

该结构提供了对在轨迹验证期间强制执行可行性约束的细粒度控制。它支持碰撞检测、关节限制合规性和速度剖面可行性的独立切换。有选择地禁用检查可以提高调试、模拟或保证满足某些约束的场景的计算性能。禁用可行性检查可能会产生不安全或物理上无法实现的轨迹。仅当通过其他方式验证约束时才应谨慎使用。</small>

#### 获取是否禁用碰撞检查 {#trajectoryfeasibilitycheckoption-get_disable_collision_check-function}

```python
def get_disable_collision_check() -> bool
```

<small>获取是否禁用碰撞检测</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

#### 获取是否禁用关节限制检查 {#trajectoryfeasibilitycheckoption-get_disable_joint_limit_check-function}

```python
def get_disable_joint_limit_check() -> bool
```

<small>获取是否禁用关节限制检查</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

#### 获取是否禁用速度可行性检查 {#trajectoryfeasibilitycheckoption-get_disable_velocity_feasibility_check-function}

```python
def get_disable_velocity_feasibility_check() -> bool
```

<small>获取是否禁用速度可行性检查</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| bool | - |

#### 打印输出 {#trajectoryfeasibilitycheckoption-print-function}

```python
def print() -> None
```

<small>打印轨迹可行性检查选项到标准输出</small>

#### 设置是否禁用碰撞检查 {#trajectoryfeasibilitycheckoption-set_disable_collision_check-function}

```python
def set_disable_collision_check(disable: bool) -> None
```

<small>设置是否禁用碰撞检测</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `disable` | bool | 需要传参 | - |

!!! warning
    禁用碰撞检查可能导致轨迹与环境发生碰撞

#### 设置是否禁用关节限制检查 {#trajectoryfeasibilitycheckoption-set_disable_joint_limit_check-function}

```python
def set_disable_joint_limit_check(disable: bool) -> None
```

<small>设置是否禁用关节限制检查</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `disable` | bool | 需要传参 | - |

!!! warning
    禁用关节限制检查可能导致轨迹超出关节限位

#### 设置是否禁用速度可行性检查 {#trajectoryfeasibilitycheckoption-set_disable_velocity_feasibility_check-function}

```python
def set_disable_velocity_feasibility_check(disable: bool) -> None
```

<small>设置是否禁用速度可行性检查</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `disable` | bool | 需要传参 | - |

!!! note
    速度可行性确保轨迹可以被机器人执行。
---

### 轨迹规划配置 {#trajectoryplanconfig-class}

<small>轨迹规划和参数化配置。

该结构配置轨迹生成参数，用于将离散运动计划转换为平滑的时间参数化轨迹。它支持单段和多路点轨迹规划。轨迹规划涉及计算沿几何路径的速度和加速度分布，同时尊重运动学约束。</small>

#### 获取最小移动时间 {#trajectoryplanconfig-get_min_move_time-function}

```python
def get_min_move_time() -> float
```

<small>获取最小运动时间（秒）</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| float | - |

#### 获取直线插值中间点 {#trajectoryplanconfig-get_move_line_intermediate_point-function}

```python
def get_move_line_intermediate_point() -> float
```

<small>获取直线运动中间点设置</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| float | - |

#### 获取路点规划预期时间 {#trajectoryplanconfig-get_way_point_plan_expected_time-function}

```python
def get_way_point_plan_expected_time() -> float
```

<small>获取路点规划期望时间</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| float | - |

#### 打印输出 {#trajectoryplanconfig-print-function}

```python
def print() -> None
```

<small>打印轨迹规划配置信息到标准输出</small>

#### 设置最小移动时间 {#trajectoryplanconfig-set_min_move_time-function}

```python
def set_min_move_time(time: SupportsFloat) -> None
```

<small>设置最小运动时间（秒）</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `time` | SupportsFloat | 需要传参 | - |

!!! note
    非零值防止运动过快；0.0 允许在运动学限制内的最高速度

#### 设置直线插值中间点 {#trajectoryplanconfig-set_move_line_intermediate_point-function}

```python
def set_move_line_intermediate_point(value: SupportsFloat) -> None
```

<small>设置直线运动中间点设置</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `value` | SupportsFloat | 需要传参 | - |

!!! note
    较高的值提高笛卡尔路径精度但增加计算成本。

#### 设置路点规划预期时间 {#trajectoryplanconfig-set_way_point_plan_expected_time-function}

```python
def set_way_point_plan_expected_time(time: SupportsFloat) -> None
```

<small>设置路点规划期望时间</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `time` | SupportsFloat | 需要传参 | - |

!!! note
    用作时间最优轨迹生成算法的提示。
---

### 轨迹点 {#trajectorypoint-class}

<small>表示机器人轨迹中的路点，指定特定时间的关节状态。joint_command_vec 的顺序必须与 [Trajectory](#trajectory-struct).joint_names 或 [Trajectory](#trajectory-struct).joint_groups（按顺序展开）定义的关节顺序一致。顺序不匹配将导致未定义行为。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `joint_command_vec` | list[[JointCommand](#jointcommand-class)] | 该路点所有关节的关节命令列表。顺序必须与 joint_names 或 joint_groups 展开顺序一致。 |
| `time_from_start_second` | float | 起始时间偏移（秒） |


---

### 扭曲速度 {#twist-class}

<small>表示刚体的线速度和角速度组合，遵循ROS标准消息格式。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `angular` | [Vector3](#vector3-class) | Angular velocity vector |
| `linear` | [Vector3](#vector3-class) | Linear velocity vector |


---

### 超声波数据 {#ultrasonicdata-class}

<small>包含带有时间戳的单个超声波距离测量。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `distance` | float | 到最近障碍物的测量距离（米）。 |
| `timestamp_ns` | int | 超声波测量时间戳（纳秒） |


---

### 超声波类型 {#ultrasonictype-enum}

<small>底盘超声波传感器探头枚举（8个方向）

识别布置在移动底盘周围的各个超声波传感器，用于全向障碍物检测和接近感测。</small>

| Enum Value | Description |
| --- | --- |
| `BACK_LEFT` | 左后超声波 |
| `BACK_RIGHT` | 右后超声波 |
| `FRONT_LEFT` | 左前超声波 |
| `FRONT_RIGHT` | 右前超声波 |
| `LEFT_LEFT` | 左侧左超声波 |
| `LEFT_RIGHT` | 左侧右超声波 |
| `RIGHT_LEFT` | 右侧左超声波 |
| `RIGHT_RIGHT` | 右侧右超声波 |


---

### 三维向量 {#vector3-class}

<small>表示三维矢量，用于力、扭矩、速度、加速度和其他矢量。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `x` | float | X分量 |
| `y` | float | Y分量 |
| `z` | float | Z分量 |


---

### 路点 {#waypoint-class}


多路点导航的目标路点定义。

### 路点可选参数 {#waypointparams-class}

<small>用于调整单个路点到达精度和运动平滑度的可选参数。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `acceleration_scale` | float | - |
| `arrival_orientation_threshold` | float | - |
| `arrival_position_threshold_x` | float | - |
| `arrival_position_threshold_y` | float | - |
| `jerk_scale` | float | - |
| `velocity_scale` | float | - |


---

### 全身控制异常 {#wbcexception-class}


将 MotionStatus 枚举值转换为字符串。

### 力与力矩 {#wrench-class}

<small>力与力矩相关说明。</small>

##### Member Variables

| Name | Type | Description |
| --- | --- | --- |
| `force` | [Vector3](#vector3-class) | Force vector |
| `torque` | [Vector3](#vector3-class) | Torque vector |

#### 检查运动状态 {#wrench-check_motion_status-function}

```python
def check_motion_status(status: MotionStatus) -> str
```

<small>检查当前运动状态，验证运动是否满足约束条件。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `status` | [MotionStatus](#motionstatus-enum) | 需要传参 | 运动状态 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| str | str：运动状态的字符串表示。 |

#### 创建 JointStates 实例 {#wrench-create_joint_state-function}

```python
def create_joint_state() -> JointStates
```

<small>创建一个 JointStates 实例。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [JointStates](#jointstates-class) | JointStates：新的关节状态对象。 |

#### 创建参数 {#wrench-create_parameter-function}

```python
def create_parameter(
    direct_execute: bool,
    blocking: bool,
    timeout: SupportsFloat,
    actuate: str,
    tool_pose: bool,
    check_collision: bool,
    frame: str = 'base_link'
) -> Parameter
```

<small>创建运动命令参数，设置执行方式、超时、碰撞检查等选项。</small>

**参数**

| 名称 | 类型 | 默认值 | 描述 |
| --- | --- | --- | --- |
| `direct_execute` | bool | 需要传参 | 是否直接执行该运动。 |
| `blocking` | bool | 需要传参 | 是否阻塞执行直到完成。 |
| `timeout` | SupportsFloat | 需要传参 | 等待运动完成的最长时间。 |
| `actuate` | str | 需要传参 | 驱动类型（位置/速度/力矩）。 |
| `tool_pose` | bool | 需要传参 | 该运动是否针对工具位姿。 |
| `check_collision` | bool | 需要传参 | 是否进行碰撞检测。 |
| `frame` | str | `'base_link'` | 运动使用的坐标系，默认值为 "base_link"。 |

**返回值**

| 类型 | 描述 |
| --- | --- |
| [Parameter](#parameter-class) | Parameter：新的 Parameter 实例。 |

#### 创建 PoseState 实例 {#wrench-create_pose_state-function}

```python
def create_pose_state() -> PoseState
```

<small>创建一个 PoseState 实例。</small>

**返回值**

| 类型 | 描述 |
| --- | --- |
| [PoseState](#posestate-class) | PoseState：新的位姿状态对象。 |


---
