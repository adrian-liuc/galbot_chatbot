<div class="deployment-mode-grid">
  <a class="deployment-mode-card" href="./installation_robot_deployment.md">
    <strong>机器人端部署</strong>
    <span>程序运行在机器人 Orin 上，适合生产环境与实时性要求高的应用。</span>
  </a>
  <a class="deployment-mode-card" href="./installation_pc_deployment.md">
    <strong>PC端部署</strong>
    <span>程序运行在 PC 上，支持 Ubuntu、WSL2、VMWare 开发调试环境。</span>
  </a>
  <a class="deployment-mode-card" href="./installation_docker_deployment.md">
    <strong>Docker部署</strong>
    <span>SDK 与运行依赖放在容器内，适合需要隔离环境的场景。</span>
  </a>
</div>

# Docker部署

**适用场景：** 需要与宿主机隔离的环境

### 1. 环境配置

- 需安装 **Docker** 与 **Docker Compose**
- 可参考 **PC端部署** 中第一、第二章节，完成网线连接、修改机器人`embosa_ip_config.json` 等配置

### 2. 获取镜像

示例：

```bash
docker pull galbot/galbot_sdk:1.8.0
```
可根据实际需要版本，替换galbot_sdk:1.8.0中版本号

### 3. 启动容器

进入SDK产出中docker路径，执行run脚本即可启动镜像

```bash
cd GalbotSDK/docker
./run.sh
```
容器内已安装好SDK动态库与运行环境

---
